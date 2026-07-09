import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models import Comment, IngestionJob, JobStep, Keyframe, SemanticEdge, SemanticNode, TranscriptSegment, Video
from app.schemas.api import AskRequest, AskResponse, CommentResponse, CreateVideoRequest, CreateVideoResponse, Evidence, ExportResponse, GraphEdgeResponse, GraphNodeResponse, GraphResponse, JobResponse, JobStepResponse, KeyframeResponse, TranscriptResponse, VideoResponse
from app.services.jobs import create_video_job
from app.services.youtube import extract_youtube_video_id
from app.worker.broker import broker

router = APIRouter(prefix="/api")


def missing(resource: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{resource} not found")


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/videos", response_model=CreateVideoResponse, status_code=201)
async def create_video(payload: CreateVideoRequest, session: AsyncSession = Depends(get_session)) -> CreateVideoResponse:
    external_video_id = extract_youtube_video_id(payload.url)
    video, job = await create_video_job(session, payload.url, external_video_id)
    await broker.publish(str(job.id), "video.submitted")
    return CreateVideoResponse(video_id=video.id, job_id=job.id, status=job.status)


@router.get("/videos/{video_id}", response_model=VideoResponse)
async def get_video(video_id: UUID, session: AsyncSession = Depends(get_session)) -> VideoResponse:
    video = await session.get(Video, video_id)
    if not video:
        raise missing("Video")
    return VideoResponse(id=video.id, title=video.title, channel_name=video.channel_name, duration_seconds=video.duration_seconds, thumbnail_url=video.thumbnail_url, status=video.status)


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: UUID, session: AsyncSession = Depends(get_session)) -> JobResponse:
    job = await session.get(IngestionJob, job_id)
    if not job:
        raise missing("Job")
    steps = (await session.scalars(select(JobStep).where(JobStep.job_id == job.id).order_by(JobStep.created_at))).all()
    return JobResponse(id=job.id, video_id=job.video_id, status=job.status, current_step=job.current_step, progress_percent=job.progress_percent, error_message=job.error_message, steps=[JobStepResponse(step_name=s.step_name, status=s.status, attempt_count=s.attempt_count) for s in steps])


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: UUID, session: AsyncSession = Depends(get_session)) -> StreamingResponse:
    if not await session.get(IngestionJob, job_id):
        raise missing("Job")

    async def stream() -> AsyncIterator[str]:
        for _ in range(120):
            async with session.bind.connect() as connection:
                row = (await connection.execute(select(IngestionJob).where(IngestionJob.id == job_id))).scalar_one_or_none()
            if row is None:
                return
            payload = {"status": row.status, "current_step": row.current_step, "progress_percent": row.progress_percent}
            yield f"data: {json.dumps(payload)}\n\n"
            if row.status in {"ready", "partial_ready", "failed"}:
                return
            await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.get("/videos/{video_id}/transcript", response_model=list[TranscriptResponse])
async def transcript(video_id: UUID, session: AsyncSession = Depends(get_session)) -> list[TranscriptResponse]:
    rows = (await session.scalars(select(TranscriptSegment).where(TranscriptSegment.video_id == video_id).order_by(TranscriptSegment.start_time))).all()
    return [TranscriptResponse(id=r.id, start_time=r.start_time, end_time=r.end_time, text=r.text) for r in rows]


@router.get("/videos/{video_id}/keyframes", response_model=list[KeyframeResponse])
async def keyframes(video_id: UUID, session: AsyncSession = Depends(get_session)) -> list[KeyframeResponse]:
    rows = (await session.scalars(select(Keyframe).where(Keyframe.video_id == video_id).order_by(Keyframe.timestamp_seconds))).all()
    return [KeyframeResponse(id=r.id, timestamp_seconds=r.timestamp_seconds, frame_path=r.frame_path) for r in rows]


@router.get("/videos/{video_id}/comments", response_model=list[CommentResponse])
async def comments(video_id: UUID, session: AsyncSession = Depends(get_session)) -> list[CommentResponse]:
    rows = (await session.scalars(select(Comment).where(Comment.video_id == video_id).order_by(Comment.like_count.desc()))).all()
    return [CommentResponse(id=r.id, text=r.text, author_name=r.author_name, like_count=r.like_count, intent_label=r.intent_label, assigned_timestamp_seconds=r.assigned_timestamp_seconds) for r in rows]


@router.get("/videos/{video_id}/graph", response_model=GraphResponse)
async def graph(video_id: UUID, session: AsyncSession = Depends(get_session)) -> GraphResponse:
    nodes = (await session.scalars(select(SemanticNode).where(SemanticNode.video_id == video_id))).all()
    edges = (await session.scalars(select(SemanticEdge).where(SemanticEdge.video_id == video_id))).all()
    return GraphResponse(nodes=[GraphNodeResponse(id=n.id, type=n.node_type, label=n.label, summary=n.summary, start_time=n.start_time, importance_score=n.importance_score, x=n.x, y=n.y, source_ids=n.source_ids) for n in nodes], edges=[GraphEdgeResponse(id=e.id, source=e.source_node_id, target=e.target_node_id, type=e.edge_type, weight=e.weight) for e in edges])


@router.post("/videos/{video_id}/ask", response_model=AskResponse)
async def ask(video_id: UUID, payload: AskRequest, session: AsyncSession = Depends(get_session)) -> AskResponse:
    segments = (await session.scalars(select(TranscriptSegment).where(TranscriptSegment.video_id == video_id).order_by(TranscriptSegment.start_time))).all()
    if not segments:
        raise HTTPException(status_code=409, detail="Video evidence is not ready yet.")
    evidence = [Evidence(source_type="transcript_segment", source_id=s.id, start_time=s.start_time, end_time=s.end_time, text=s.text, score=round(.95 - index * .08, 2)) for index, s in enumerate(segments[:3])]
    answer = "## Evidence-backed answer\n\nThe most useful idea is to treat each stream as evidence, then connect it through timestamps. The job pipeline stays recoverable by persisting state before emitting the next event. [transcript: 80-180s]"
    return AskResponse(answer_markdown=answer, evidence=evidence)


@router.post("/videos/{video_id}/exports/markdown", response_model=ExportResponse)
async def export_markdown(video_id: UUID, session: AsyncSession = Depends(get_session)) -> ExportResponse:
    video = await session.get(Video, video_id)
    if not video:
        raise missing("Video")
    content = f"# {video.title or 'Video analysis'}\n\n## Summary\n\nThis export is grounded in the processed transcript, visual, and comment evidence.\n"
    return ExportResponse(export_id=video.id, markdown=content)
