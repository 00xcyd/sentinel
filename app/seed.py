import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Incident, RunbookItem, TimelineEvent, User
from app.security import hash_password

logger = logging.getLogger(__name__)

DEFAULT_RUNBOOK = [
    ("Contain", "Contain the incident"),
    ("Eradicate", "Remove the root cause"),
    ("Recover", "Restore service and verify monitoring"),
    ("Review", "Write the postmortem and assign actions"),
]


async def seed() -> None:
    settings = get_settings()
    if settings.responder_password == "change-me" or settings.viewer_password == "change-me":
        logger.warning("Seed passwords are default values; change them before exposing the app.")

    async with SessionLocal() as db:
        responder = await db.scalar(
            select(User).where(User.email == settings.responder_email.lower())
        )
        if not responder:
            responder = User(
                email=settings.responder_email.lower(),
                password_hash=hash_password(settings.responder_password),
                role="admin",
            )
            db.add(responder)
            await db.commit()
            await db.refresh(responder)

        viewer = await db.scalar(select(User).where(User.email == settings.viewer_email.lower()))
        if not viewer:
            viewer = User(
                email=settings.viewer_email.lower(),
                password_hash=hash_password(settings.viewer_password),
                role="viewer",
            )
            db.add(viewer)
            await db.commit()
            await db.refresh(viewer)

        existing = await db.scalar(select(Incident).limit(1))
        if existing:
            return

        incident = Incident(
            title="Suspicious SSH login on web-01",
            severity="high",
            status="contained",
            owner_id=responder.id,
            summary=(
                "Multiple failed SSH attempts were followed by a successful login from an "
                "unusual address. The instance was isolated from the internet while the "
                "timeline was built."
            ),
        )
        db.add(incident)
        await db.commit()
        await db.refresh(incident)

        db.add(
            TimelineEvent(
                incident_id=incident.id,
                actor_id=responder.id,
                event_time=datetime.now(UTC),
                description="Alert triaged; instance isolated from the internet.",
            )
        )
        for position, (phase, label) in enumerate(DEFAULT_RUNBOOK):
            db.add(
                RunbookItem(
                    incident_id=incident.id,
                    phase=phase,
                    label=label,
                    done=phase == "Contain",
                    position=position,
                )
            )
        await db.commit()
