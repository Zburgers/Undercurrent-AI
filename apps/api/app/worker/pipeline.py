import asyncio
import json
import logging
from datetime import datetime, timezone
from time import perf_counter
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import JobStatus, OPTIONAL_STEPS, REQUIRED_STEPS, StepStatus
from app.db.session import SessionLocal
from app.models import IngestionJob, JobStep, Video
from app.services.jobs import (
    claim_step,
    complete_claimed_step,
    fail_claimed_step,
    skip_claimed_step,
)

logger = logging.getLogger(__name__)


class StageProvider(Protocol):
    async def persist_stage(
        self, session: AsyncSession, video: Video, step_name: str
    ) -> None: ...


class MockStageProvider:
    async def persist_stage(
        self, session: AsyncSession, video: Video, step_name: str
    ) -> None:
        from app.worker.mock_pipeline import persist_mock_stage

        await persist_mock_stage(session, video, step_name)


def get_stage_provider(name: str) -> StageProvider:
    if name == "mock":
        return MockStageProvider()
    if name == "youtube_official":
        from app.worker.official_youtube import OfficialYouTubeStageProvider

        return OfficialYouTubeStageProvider()
    if name == "local_research":
        from app.worker.local_research import LocalResearchStageProvider

        return LocalResearchStageProvider()
    raise RuntimeError(
        f"Ingestion provider {name!r} is not available. "
        "Use 'mock'; external adapters must be installed and configured explicitly."
    )


async def run_pipeline(job_id: UUID, provider: StageProvider | None = None) -> None:
    """Execute stages with canonical state and output committed atomically."""
    for step_name in REQUIRED_STEPS:
        started = perf_counter()
        video_id: UUID | None = None
        attempt = 0
        async with SessionLocal.begin() as session:
            claimed = await claim_step(session, job_id, step_name)
        if not claimed:
            async with SessionLocal() as session:
                status = await session.scalar(
                    select(JobStep.status).where(
                        JobStep.job_id == job_id, JobStep.step_name == step_name
                    )
                )
            if status in {StepStatus.COMPLETE.value, StepStatus.SKIPPED.value}:
                continue
            return
        try:
            async with SessionLocal.begin() as session:
                job = await session.scalar(
                    select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
                )
                if job is None:
                    return
                video_id = job.video_id
                attempt = await session.scalar(
                    select(JobStep.attempt_count).where(
                        JobStep.job_id == job_id, JobStep.step_name == step_name
                    )
                ) or 0
                if provider is None:
                    provider_name = get_settings().ingestion_provider
                    if provider_name == "auto":
                        provider_name = {
                            "local_research": "local_research",
                            "official_api_only": "youtube_official",
                        }.get(job.ingestion_mode, job.ingestion_mode)
                    provider = get_stage_provider(provider_name)
                video = await session.get(Video, job.video_id)
                if video is None:
                    raise RuntimeError("Video does not exist")
                await provider.persist_stage(session, video, step_name)
                await complete_claimed_step(session, job, step_name)
            outcome = StepStatus.COMPLETE.value
        except Exception as error:
            async with SessionLocal.begin() as session:
                if step_name in OPTIONAL_STEPS:
                    await skip_claimed_step(session, job_id, step_name, str(error))
                else:
                    await fail_claimed_step(session, job_id, step_name, str(error))
            outcome = (
                StepStatus.SKIPPED.value
                if step_name in OPTIONAL_STEPS
                else StepStatus.FAILED.value
            )
            logger.error(
                json.dumps(
                    {
                        "job_id": str(job_id),
                        "video_id": str(video_id) if video_id else None,
                        "step_name": step_name,
                        "attempt": attempt,
                        "duration_ms": round((perf_counter() - started) * 1000),
                        "status": outcome,
                        "error": str(error),
                    }
                )
            )
            if step_name not in OPTIONAL_STEPS:
                return
        else:
            logger.info(
                json.dumps(
                    {
                        "job_id": str(job_id),
                        "video_id": str(video_id) if video_id else None,
                        "step_name": step_name,
                        "attempt": attempt,
                        "duration_ms": round((perf_counter() - started) * 1000),
                        "status": outcome,
                    }
                )
            )
        await asyncio.sleep(0.12)

    async with SessionLocal.begin() as session:
        job = await session.scalar(
            select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
        )
        if job is None:
            return
        statuses = (
            await session.scalars(select(JobStep.status).where(JobStep.job_id == job.id))
        ).all()
        terminal = {StepStatus.COMPLETE.value, StepStatus.SKIPPED.value}
        if statuses and all(status in terminal for status in statuses):
            job.status = (
                JobStatus.PARTIAL_READY.value
                if StepStatus.SKIPPED.value in statuses
                else JobStatus.READY.value
            )
            job.progress_percent = 100
            job.finished_at = datetime.now(timezone.utc)
            video = await session.get(Video, job.video_id)
            if video is not None:
                video.status = job.status
