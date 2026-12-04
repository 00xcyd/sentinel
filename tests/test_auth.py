from tests.conftest import csrf_token, login


async def test_login_and_audit(client, seeded_users):
    await login(client, "responder@example.com", "responder-pass")
    page = await client.get("/")
    assert page.status_code == 200
    assert "Incidents" in page.text

    audit = await client.get("/audit")
    assert audit.status_code == 200
    assert "Audit log" in audit.text


async def test_login_rejects_wrong_password(client, seeded_users):
    token = await csrf_token(client, "/login")
    response = await client.post(
        "/login",
        data={"email": "responder@example.com", "password": "wrong", "csrf": token},
        follow_redirects=False,
    )
    assert response.status_code == 401
