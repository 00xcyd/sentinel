import hashlib

from sqlalchemy import select

from app.models import Evidence
from tests.conftest import create_incident, csrf_token, login


async def test_evidence_hash_matches_upload(client, session_factory, seeded_users):
    await login(client, "responder@example.com", "responder-pass")
    incident_id = await create_incident(client)

    payload = b"sentinel evidence payload"
    expected = hashlib.sha256(payload).hexdigest()
    token = await csrf_token(client, f"/incidents/{incident_id}")

    response = await client.post(
        f"/incidents/{incident_id}/evidence",
        data={"csrf": token, "notes": "Synthetic log excerpt"},
        files={"file": ("evidence.txt", payload, "text/plain")},
        follow_redirects=False,
    )
    assert response.status_code == 303

    async with session_factory() as session:
        evidence = (
            await session.scalars(select(Evidence).where(Evidence.incident_id == incident_id))
        ).one()
        assert evidence.sha256 == expected
        assert evidence.size == len(payload)
        assert evidence.notes == "Synthetic log excerpt"

    page = await client.get(f"/incidents/{incident_id}")
    assert expected in page.text
    assert "evidence.txt" in page.text
