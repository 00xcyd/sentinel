import hashlib
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_db
from app.models import AuditLog, Evidence, Incident, RunbookItem, TimelineEvent, User
from app.security import get_csrf, require_responder, require_user, verify_csrf
from app.templating import templates

router = APIRouter()

SEVERITIES = ["critical", "high", "medium", "low"]
STATUSES = ["open", "contained", "eradicated", "recovered", "closed"]
DEFAULT_RUNBOOK = [
    ("Contain", "Contain the incident"),
    ("Eradicate", "Remove the root cause"),
    ("Recover", "Restore service and verify monitoring"),
    ("Review", "Write the postmortem and assign actions"),
]
MAX_EVIDENCE_BYTES = 5 * 1024 * 1024


def _can_edit(user: User) -> bool:
    return user.role in {"admin", "responder"}


async def _get_incident(db: AsyncSession, incident_id: int) -> Incident:
    incident = await db.scalar(
        select(Incident)
        .options(
            selectinload(Incident.owner),
            selectinload(Incident.runbook),
            selectinload(Incident.timeline).selectinload(TimelineEvent.actor),
            selectinload(Incident.evidence).selectinload(Evidence.uploader),
        )
        .where(Incident.id == incident_id)
    )
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@router.get("/")
async def list_incidents(
    request: Request,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
):
    incidents = (
        await db.scalars(
            select(Incident)
            .options(selectinload(Incident.owner))
            .order_by(Incident.created_at.desc())
        )
    ).all()
    return templates.TemplateResponse(
        request=request,
        name="incidents.html",
        context={
            "user": user,
            "csrf": get_csrf(request),
            "active": "incidents",
            "incidents": incidents,
            "can_edit": _can_edit(user),
        },
    )


@router.get("/incidents/new")
async def new_incident_page(
    request: Request,
    user: User = Depends(require_responder),
):
    return templates.TemplateResponse(
        request=request,
        name="incident_form.html",
        context={
            "user": user,
            "csrf": get_csrf(request),
            "active": "new",
            "severities": SEVERITIES,
            "error": None,
            "form": {"title": "", "severity": "high", "summary": ""},
        },
    )


@router.post("/incidents")
async def create_incident(
    request: Request,
    title: str = Form(...),
    severity: str = Form(...),
    summary: str = Form(...),
    csrf: str = Form(...),
    user: User = Depends(require_responder),
    db: AsyncSession = Depends(get_db),
):
    verify_csrf(request, csrf)
    form = {"title": title.strip(), "severity": severity, "summary": summary.strip()}
    if not form["title"] or not form["summary"] or severity not in SEVERITIES:
        return templates.TemplateResponse(
            request=request,
            name="incident_form.html",
            context={
                "user": user,
                "csrf": get_csrf(request),
                "active": "new",
                "severities": SEVERITIES,
                "error": "Provide a title, a valid severity, and a summary.",
                "form": form,
            },
            status_code=400,
        )

    incident = Incident(
        title=form["title"],
        severity=form["severity"],
        summary=form["summary"],
        owner_id=user.id,
    )
    db.add(incident)
    await db.commit()
    await db.refresh(incident)
    for position, (phase, label) in enumerate(DEFAULT_RUNBOOK):
        db.add(
            RunbookItem(
                incident_id=incident.id,
                phase=phase,
                label=label,
                position=position,
            )
        )
    db.add(
        AuditLog(
            user_id=user.id,
            action="incident.create",
            entity="incident",
            entity_id=str(incident.id),
            detail=f"Created {form['severity']} incident",
        )
    )
    await db.commit()
    return RedirectResponse(f"/incidents/{incident.id}", status_code=303)


@router.get("/incidents/{incident_id}")
async def incident_detail(
    request: Request,
    incident_id: int,
    user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await _get_incident(db, incident_id)
    return templates.TemplateResponse(
        request=request,
        name="incident_detail.html",
        context={
            "user": user,
            "csrf": get_csrf(request),
            "active": "incidents",
            "incident": incident,
            "statuses": STATUSES,
            "can_edit": _can_edit(user),
        },
    )


@router.post("/incidents/{incident_id}/timeline")
async def add_timeline_event(
    request: Request,
    incident_id: int,
    description: str = Form(...),
    event_time: str = Form(""),
    csrf: str = Form(...),
    user: User = Depends(require_responder),
    db: AsyncSession = Depends(get_db),
):
    verify_csrf(request, csrf)
    incident = await _get_incident(db, incident_id)
    description = description.strip()
    if not description:
        raise HTTPException(status_code=400, detail="Description is required")

    when = datetime.now(UTC)
    if event_time.strip():
        try:
            when = datetime.fromisoformat(event_time)
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid event time") from exc

    db.add(
        TimelineEvent(
            incident_id=incident.id,
            actor_id=user.id,
            event_time=when,
            description=description,
        )
    )
    db.add(
        AuditLog(
            user_id=user.id,
            action="incident.timeline",
            entity="incident",
            entity_id=str(incident.id),
            detail="Added timeline event",
        )
    )
    await db.commit()
    return RedirectResponse(f"/incidents/{incident.id}", status_code=303)


@router.post("/incidents/{incident_id}/runbook/{item_id}")
async def toggle_runbook_item(
    request: Request,
    incident_id: int,
    item_id: int,
    csrf: str = Form(...),
    user: User = Depends(require_responder),
    db: AsyncSession = Depends(get_db),
):
    verify_csrf(request, csrf)
    item = await db.scalar(
        select(RunbookItem).where(
            RunbookItem.id == item_id,
            RunbookItem.incident_id == incident_id,
        )
    )
    if not item:
        raise HTTPException(status_code=404, detail="Runbook item not found")

    item.done = not item.done
    db.add(
        AuditLog(
            user_id=user.id,
            action="incident.runbook",
            entity="runbook_item",
            entity_id=str(item.id),
            detail=f"{item.phase}: {'done' if item.done else 'reopened'}",
        )
    )
    await db.commit()
    return RedirectResponse(f"/incidents/{incident_id}", status_code=303)


@router.post("/incidents/{incident_id}/evidence")
async def upload_evidence(
    request: Request,
    incident_id: int,
    file: UploadFile = File(...),
    notes: str = Form(""),
    csrf: str = Form(...),
    user: User = Depends(require_responder),
    db: AsyncSession = Depends(get_db),
):
    verify_csrf(request, csrf)
    incident = await _get_incident(db, incident_id)
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Evidence file is empty")
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Evidence file exceeds 5 MB")

    digest = hashlib.sha256(data).hexdigest()
    evidence = Evidence(
        incident_id=incident.id,
        filename=file.filename or "evidence.bin",
        content_type=file.content_type or "application/octet-stream",
        size=len(data),
        sha256=digest,
        notes=notes.strip(),
        uploaded_by=user.id,
    )
    db.add(evidence)
    db.add(
        AuditLog(
            user_id=user.id,
            action="incident.evidence",
            entity="incident",
            entity_id=str(incident.id),
            detail=f"Registered evidence {evidence.filename}",
        )
    )
    await db.commit()
    return RedirectResponse(f"/incidents/{incident.id}", status_code=303)


@router.post("/incidents/{incident_id}/postmortem")
async def update_postmortem(
    request: Request,
    incident_id: int,
    root_cause: str = Form(""),
    impact: str = Form(""),
    new_status: str = Form(...),
    csrf: str = Form(...),
    user: User = Depends(require_responder),
    db: AsyncSession = Depends(get_db),
):
    verify_csrf(request, csrf)
    if new_status not in STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")

    incident = await _get_incident(db, incident_id)
    incident.root_cause = root_cause.strip()
    incident.impact = impact.strip()
    incident.status = new_status
    incident.closed_at = datetime.now(UTC) if new_status == "closed" else None
    db.add(
        AuditLog(
            user_id=user.id,
            action="incident.postmortem",
            entity="incident",
            entity_id=str(incident.id),
            detail=f"Status set to {new_status}",
        )
    )
    await db.commit()
    return RedirectResponse(f"/incidents/{incident.id}", status_code=303)
