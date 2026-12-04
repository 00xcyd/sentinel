from tests.conftest import create_incident, csrf_token, login, logout


async def test_viewer_cannot_create_or_modify(client, seeded_users):
    await login(client, "responder@example.com", "responder-pass")
    incident_id = await create_incident(client)

    await logout(client)
    await login(client, "viewer@example.com", "viewer-pass")

    listing = await client.get("/")
    assert listing.status_code == 200
    assert "Test incident" in listing.text

    new_page = await client.get("/incidents/new")
    assert new_page.status_code == 403

    token = await csrf_token(client, "/")
    create = await client.post(
        "/incidents",
        data={
            "title": "Viewer incident",
            "severity": "low",
            "summary": "Should not be created.",
            "csrf": token,
        },
        follow_redirects=False,
    )
    assert create.status_code == 403

    timeline = await client.post(
        f"/incidents/{incident_id}/timeline",
        data={"description": "Viewer event", "csrf": token},
        follow_redirects=False,
    )
    assert timeline.status_code == 403

    evidence = await client.post(
        f"/incidents/{incident_id}/evidence",
        data={"csrf": token, "notes": "viewer"},
        files={"file": ("viewer.txt", b"viewer", "text/plain")},
        follow_redirects=False,
    )
    assert evidence.status_code == 403
