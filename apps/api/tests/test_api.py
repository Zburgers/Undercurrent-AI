from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.db.base import Base
from app.db.session import get_session
from app.main import app


@pytest.fixture
async def api_client(monkeypatch) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    monkeypatch.setattr("app.api.routes.broker.publish", AsyncMock())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_create_and_read_job_api(api_client: httpx.AsyncClient) -> None:
    response = await api_client.post(
        "/api/videos",
        json={
            "url": "https://youtu.be/dQw4w9WgXcQ",
            "ingestion_mode": "official_api_only",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    job = await api_client.get(f"/api/jobs/{payload['job_id']}")
    assert job.status_code == 200
    assert job.json()["ingestion_mode"] == "official_api_only"
    assert len(job.json()["steps"]) == 11
    library = await api_client.get("/api/videos")
    assert library.status_code == 200
    assert library.json()[0]["id"] == payload["video_id"]


async def test_api_rejects_unknown_hosts(api_client: httpx.AsyncClient) -> None:
    response = await api_client.post("/api/videos", json={"url": "https://example.com/video"})
    assert response.status_code == 422
