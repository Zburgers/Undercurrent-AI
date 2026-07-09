from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import JobStatus, REQUIRED_STEPS, StepStatus
from app.models import IngestionJob, JobStep, Video


async def create_video_job(session: AsyncSession, url: str, external_video_id: str) -> tuple[Video, IngestionJob]:
    video = Video(source_url=url, external_video_id=external_video_id, status=JobStatus.QUEUED.value)
    job = IngestionJob(video_id=video.id, status=JobStatus.QUEUED.value, progress_percent=0)
    session.add(video)
    await session.flush()
    job.video_id = video.id
    session.add(job)
    await session.flush()
    session.add_all([JobStep(job_id=job.id, step_name=name) for name in REQUIRED_STEPS])
    await session.commit()
    return video, job


async def complete_step(session: AsyncSession, job: IngestionJob, step_name: str) -> bool:
    step = await session.scalar(select(JobStep).where(JobStep.job_id == job.id, JobStep.step_name == step_name))
    if step is None or step.status == StepStatus.COMPLETE.value:
        return False
    step.status = StepStatus.COMPLETE.value
    step.attempt_count += 1
    step.finished_at = datetime.now(timezone.utc)
    job.current_step = step_name
    job.status = JobStatus.RUNNING.value
    job.progress_percent = round((REQUIRED_STEPS.index(step_name) + 1) / len(REQUIRED_STEPS) * 100, 1)
    await session.commit()
    return True


async def get_job(session: AsyncSession, job_id: UUID) -> IngestionJob | None:
    return await session.get(IngestionJob, job_id)
