from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import JobStatus, REQUIRED_STEPS, StepStatus
from app.models import IngestionJob, JobStep, Video


async def create_video_job(
    session: AsyncSession,
    url: str,
    external_video_id: str,
    ingestion_mode: str = "local_research",
) -> tuple[Video, IngestionJob, bool]:
    existing_video = await session.scalar(select(Video).where(Video.source_url == url))
    if existing_video is not None:
        existing_job = await session.scalar(
            select(IngestionJob)
            .where(IngestionJob.video_id == existing_video.id)
            .order_by(IngestionJob.created_at.desc())
        )
        if existing_job is not None:
            return existing_video, existing_job, False

    video = Video(
        source_url=url, external_video_id=external_video_id, status=JobStatus.QUEUED.value
    )
    job = IngestionJob(
        video_id=video.id,
        status=JobStatus.QUEUED.value,
        progress_percent=0,
        ingestion_mode=ingestion_mode,
    )
    session.add(video)
    await session.flush()
    job.video_id = video.id
    session.add(job)
    await session.flush()
    session.add_all([JobStep(job_id=job.id, step_name=name) for name in REQUIRED_STEPS])
    await session.commit()
    return video, job, True


async def claim_step(session: AsyncSession, job_id: UUID, step_name: str) -> bool:
    """Atomically claim one stage without allowing a duplicate delivery to run it twice."""
    job = await session.scalar(
        select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
    )
    if job is None or job.status in {
        JobStatus.READY.value,
        JobStatus.PARTIAL_READY.value,
        JobStatus.FAILED.value,
    }:
        return False
    step = await session.scalar(
        select(JobStep)
        .where(JobStep.job_id == job.id, JobStep.step_name == step_name)
        .with_for_update()
    )
    if step is None or step.status == StepStatus.COMPLETE.value:
        return False

    step_index = REQUIRED_STEPS.index(step_name)
    if step_index:
        predecessor = await session.scalar(
            select(JobStep).where(
                JobStep.job_id == job.id, JobStep.step_name == REQUIRED_STEPS[step_index - 1]
            )
        )
        if predecessor is None or predecessor.status not in {
            StepStatus.COMPLETE.value,
            StepStatus.SKIPPED.value,
        }:
            return False

    now = datetime.now(timezone.utc)
    if step.status == StepStatus.RUNNING.value:
        stale_after = timedelta(seconds=get_settings().job_step_stale_after_seconds)
        if step.started_at is not None and step.started_at > now - stale_after:
            return False

    step.status = StepStatus.RUNNING.value
    step.attempt_count += 1
    step.started_at = now
    step.finished_at = None
    step.error_message = None
    job.current_step = step_name
    job.status = JobStatus.RUNNING.value
    job.started_at = job.started_at or now
    return True


async def complete_claimed_step(session: AsyncSession, job: IngestionJob, step_name: str) -> None:
    """Complete a claimed step in the same transaction as its persisted output."""
    step = await session.scalar(
        select(JobStep)
        .where(JobStep.job_id == job.id, JobStep.step_name == step_name)
        .with_for_update()
    )
    if step is None or step.status != StepStatus.RUNNING.value:
        raise RuntimeError(f"Cannot complete unclaimed step {step_name}")
    step.status = StepStatus.COMPLETE.value
    step.finished_at = datetime.now(timezone.utc)
    job.current_step = step_name
    job.status = JobStatus.RUNNING.value
    job.progress_percent = round(
        (REQUIRED_STEPS.index(step_name) + 1) / len(REQUIRED_STEPS) * 100, 1
    )


async def fail_claimed_step(
    session: AsyncSession, job_id: UUID, step_name: str, message: str
) -> None:
    """Record a terminal failure after a stage transaction has rolled back."""
    job = await session.scalar(
        select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
    )
    if job is None:
        return
    step = await session.scalar(
        select(JobStep)
        .where(JobStep.job_id == job.id, JobStep.step_name == step_name)
        .with_for_update()
    )
    if step is not None:
        step.status = StepStatus.FAILED.value
        step.finished_at = datetime.now(timezone.utc)
        step.error_message = message
    job.status = JobStatus.FAILED.value
    job.error_message = f"{step_name}: {message}"
    job.finished_at = datetime.now(timezone.utc)


async def skip_claimed_step(
    session: AsyncSession, job_id: UUID, step_name: str, message: str
) -> None:
    """Record a recoverable non-core stage failure and allow the pipeline to continue."""
    job = await session.scalar(
        select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
    )
    if job is None:
        return
    step = await session.scalar(
        select(JobStep)
        .where(JobStep.job_id == job.id, JobStep.step_name == step_name)
        .with_for_update()
    )
    if step is not None:
        step.status = StepStatus.SKIPPED.value
        step.finished_at = datetime.now(timezone.utc)
        step.error_message = message
    warning = f"{step_name}: {message}"
    job.error_message = f"{job.error_message}; {warning}" if job.error_message else warning
    job.progress_percent = round(
        (REQUIRED_STEPS.index(step_name) + 1) / len(REQUIRED_STEPS) * 100, 1
    )


async def get_job(session: AsyncSession, job_id: UUID) -> IngestionJob | None:
    return await session.get(IngestionJob, job_id)
