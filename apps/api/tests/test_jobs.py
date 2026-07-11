from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.enums import JobStatus, StepStatus
from app.db.base import Base
import app.models  # noqa: F401
from app.models import IngestionJob, JobStep
from app.services.jobs import claim_step, complete_claimed_step, create_video_job, skip_claimed_step


@pytest.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_job_creation_is_idempotent_and_step_output_can_complete_after_claim(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    async with session_factory() as session:
        video, job, created = await create_video_job(session, url, "dQw4w9WgXcQ")
        same_video, same_job, duplicate = await create_video_job(session, url, "dQw4w9WgXcQ")

    assert created is True
    assert duplicate is False
    assert same_video.id == video.id
    assert same_job.id == job.id

    async with session_factory.begin() as session:
        assert await claim_step(session, job.id, "metadata_fetch") is True

    async with session_factory.begin() as session:
        claimed_job = await session.get(IngestionJob, job.id)
        assert claimed_job is not None
        await complete_claimed_step(session, claimed_job, "metadata_fetch")

    async with session_factory() as session:
        persisted_job = await session.get(IngestionJob, job.id)
        step = await session.scalar(
            select(JobStep).where(JobStep.job_id == job.id, JobStep.step_name == "metadata_fetch")
        )

    assert persisted_job is not None
    assert persisted_job.status == JobStatus.RUNNING.value
    assert step is not None
    assert step.status == StepStatus.COMPLETE.value
    assert step.attempt_count == 1


async def test_skipped_optional_step_allows_successor_claim(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        _, job, _ = await create_video_job(
            session, "https://youtu.be/SkipStep001", "SkipStep001"
        )
    async with session_factory.begin() as session:
        assert await claim_step(session, job.id, "metadata_fetch")
        claimed_job = await session.get(IngestionJob, job.id)
        assert claimed_job is not None
        await complete_claimed_step(session, claimed_job, "metadata_fetch")
    async with session_factory.begin() as session:
        assert await claim_step(session, job.id, "transcript_process")
        claimed_job = await session.get(IngestionJob, job.id)
        assert claimed_job is not None
        await complete_claimed_step(session, claimed_job, "transcript_process")
    async with session_factory.begin() as session:
        assert await claim_step(session, job.id, "comments_process")
    async with session_factory.begin() as session:
        await skip_claimed_step(session, job.id, "comments_process", "API unavailable")
    async with session_factory.begin() as session:
        assert await claim_step(session, job.id, "frames_extract")
