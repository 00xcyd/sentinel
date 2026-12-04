import re

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db import Base, get_db
from app.main import app
from app.models import User
from app.security import hash_password


@pytest_asyncio.fixture
async def test_engine(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(test_engine):
    return async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def seeded_users(session_factory):
    async with session_factory() as session:
        responder = User(
            email="responder@example.com",
            password_hash=hash_password("responder-pass"),
            role="admin",
        )
        viewer = User(
            email="viewer@example.com",
            password_hash=hash_password("viewer-pass"),
            role="viewer",
        )
        session.add_all([responder, viewer])
        await session.commit()
        await session.refresh(responder)
        await session.refresh(viewer)
        return responder, viewer


async def csrf_token(client: AsyncClient, path: str) -> str:
    response = await client.get(path)
    match = re.search(r'name="csrf" value="([^"]+)"', response.text)
    assert match, f"CSRF token not found on {path}"
    return match.group(1)


async def login(client: AsyncClient, email: str, password: str) -> None:
    token = await csrf_token(client, "/login")
    response = await client.post(
        "/login",
        data={"email": email, "password": password, "csrf": token},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text


async def logout(client: AsyncClient) -> None:
    token = await csrf_token(client, "/")
    response = await client.post(
        "/logout",
        data={"csrf": token},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text


async def create_incident(client: AsyncClient) -> int:
    token = await csrf_token(client, "/incidents/new")
    response = await client.post(
        "/incidents",
        data={
            "title": "Test incident",
            "severity": "high",
            "summary": "A synthetic incident for the test suite.",
            "csrf": token,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text
    return int(response.headers["location"].rsplit("/", 1)[1])
