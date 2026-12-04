from sqlalchemy import select

from app.models import Incident, RunbookItem, TimelineEvent
from tests.conftest import create_incident, csrf_token, login


async def test_responder_can_run_incident_workflow(client, session_factory, seeded_users):
    await login(client, "responder@example.com", "responder-pass")
    incident_id = await create_incident(client)

    detail = await client.get(f"/incidents/{incident_id}")
    assert detail.status_code == 200
    assert "Timeline" in detail.text
    assert "Runbook" in detail.text

    async with session_factory() as session:
        incident = await session.get(Incident, incident_id)
        assert incident is not None
        runbook = (
            await session.scalars(select(RunbookItem).where(RunbookItem.incident_id == incident_id))
        ).all()
        assert len(runbook) == 4
        item_id = runbook[0].id

    token = await csrf_token(client, f"/incidents/{incident_id}")
    timeline = await client.post(
        f"/incidents/{incident_id}/timeline",
        data={
            "description": "Isolated the instance and preserved logs.",
            "event_time": "2026-12-04T13:00",
            "csrf": token,
        },
        follow_redirects=False,
    )
    assert timeline.status_code == 303

    toggle = await client.post(
        f"/incidents/{incident_id}/runbook/{item_id}",
        data={"csrf": token},
        follow_redirects=False,
    )
    assert toggle.status_code == 303

    postmortem = await client.post(
        f"/incidents/{incident_id}/postmortem",
        data={
            "root_cause": "Weak SSH exposure",
            "impact": "No data loss; one host isolated",
            "new_status": "closed",
            "csrf": token,
        },
        follow_redirects=False,
    )
    assert postmortem.status_code == 303

    async with session_factory() as session:
        incident = await session.get(Incident, incident_id)
        assert incident is not None
        assert incident.status == "closed"
        assert incident.closed_at is not None
        events = (
            await session.scalars(
                select(TimelineEvent).where(TimelineEvent.incident_id == incident_id)
            )
        ).all()
        assert len(events) == 1
        item = await session.get(RunbookItem, item_id)
        assert item is not None
        assert item.done is True
