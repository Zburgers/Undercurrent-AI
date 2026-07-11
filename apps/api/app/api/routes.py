import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal, get_session
from app.core.config import get_settings
from app.core.enums import REQUIRED_STEPS
from app.models import (
    AnalysisReport,
    Comment,
    IngestionJob,
    JobStep,
    Keyframe,
    SavedExport,
    SemanticEdge,
    SemanticNode,
    TranscriptSegment,
    Video,
)
from app.schemas.api import (
    AskRequest,
    AskResponse,
    CommentResponse,
    CreateVideoRequest,
    CreateVideoResponse,
    Evidence,
    ExportResponse,
    GenerateReportRequest,
    GraphEdgeResponse,
    GraphNodeResponse,
    GraphResponse,
    JobResponse,
    JobStepResponse,
    KeyframeResponse,
    ReportResponse,
    ReportsResponse,
    TranscriptResponse,
    VideoResponse,
)
from app.services.jobs import create_video_job
from app.services.analysis import get_analysis_provider
from app.services.retrieval import retrieve_evidence
from app.services.youtube import extract_youtube_video_id
from app.worker.broker import broker

router = APIRouter(prefix="/api")


def missing(resource: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{resource} not found")


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/videos", response_model=CreateVideoResponse, status_code=201)
async def create_video(
    payload: CreateVideoRequest, session: AsyncSession = Depends(get_session)
) -> CreateVideoResponse:
    external_video_id = extract_youtube_video_id(payload.url)
    video, job, created = await create_video_job(
        session, payload.url, external_video_id, payload.ingestion_mode.value
    )
    if created:
        await broker.publish(str(job.id), "video.submitted")
    return CreateVideoResponse(video_id=video.id, job_id=job.id, status=job.status)


@router.get("/videos/{video_id}", response_model=VideoResponse)
async def get_video(video_id: UUID, session: AsyncSession = Depends(get_session)) -> VideoResponse:
    video = await session.get(Video, video_id)
    if not video:
        raise missing("Video")
    return VideoResponse(
        id=video.id,
        title=video.title,
        channel_name=video.channel_name,
        duration_seconds=video.duration_seconds,
        thumbnail_url=video.thumbnail_url,
        status=video.status,
    )


@router.get("/videos", response_model=list[VideoResponse])
async def list_videos(session: AsyncSession = Depends(get_session)) -> list[VideoResponse]:
    rows = (
        await session.scalars(select(Video).order_by(Video.created_at.desc()).limit(100))
    ).all()
    return [
        VideoResponse(
            id=row.id,
            title=row.title,
            channel_name=row.channel_name,
            duration_seconds=row.duration_seconds,
            thumbnail_url=row.thumbnail_url,
            status=row.status,
        )
        for row in rows
    ]


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: UUID, session: AsyncSession = Depends(get_session)) -> JobResponse:
    job = await session.get(IngestionJob, job_id)
    if not job:
        raise missing("Job")
    steps = (
        await session.scalars(
            select(JobStep)
            .where(JobStep.job_id == job.id)
            .order_by(
                case(
                    {name: index for index, name in enumerate(REQUIRED_STEPS)},
                    value=JobStep.step_name,
                )
            )
        )
    ).all()
    return JobResponse(
        id=job.id,
        video_id=job.video_id,
        ingestion_mode=job.ingestion_mode,
        status=job.status,
        current_step=job.current_step,
        progress_percent=job.progress_percent,
        error_message=job.error_message,
        steps=[
            JobStepResponse(step_name=s.step_name, status=s.status, attempt_count=s.attempt_count)
            for s in steps
        ],
    )


@router.get("/jobs/{job_id}/events")
async def job_events(
    job_id: UUID, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    if not await session.get(IngestionJob, job_id):
        raise missing("Job")

    async def stream() -> AsyncIterator[str]:
        for _ in range(120):
            async with SessionLocal() as event_session:
                row = await event_session.get(IngestionJob, job_id)
            if row is None:
                return
            payload = {
                "status": row.status,
                "current_step": row.current_step,
                "progress_percent": row.progress_percent,
            }
            yield f"data: {json.dumps(payload)}\n\n"
            if row.status in {"ready", "partial_ready", "failed"}:
                return
            await asyncio.sleep(1)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.get("/videos/{video_id}/transcript", response_model=list[TranscriptResponse])
async def transcript(
    video_id: UUID, session: AsyncSession = Depends(get_session)
) -> list[TranscriptResponse]:
    rows = (
        await session.scalars(
            select(TranscriptSegment)
            .where(TranscriptSegment.video_id == video_id)
            .order_by(TranscriptSegment.start_time)
        )
    ).all()
    return [
        TranscriptResponse(id=r.id, start_time=r.start_time, end_time=r.end_time, text=r.text)
        for r in rows
    ]


@router.get("/videos/{video_id}/keyframes", response_model=list[KeyframeResponse])
async def keyframes(
    video_id: UUID, session: AsyncSession = Depends(get_session)
) -> list[KeyframeResponse]:
    rows = (
        await session.scalars(
            select(Keyframe)
            .where(Keyframe.video_id == video_id)
            .order_by(Keyframe.timestamp_seconds)
        )
    ).all()
    return [
        KeyframeResponse(id=r.id, timestamp_seconds=r.timestamp_seconds, frame_path=r.frame_path)
        for r in rows
    ]


@router.get("/videos/{video_id}/comments", response_model=list[CommentResponse])
async def comments(
    video_id: UUID, session: AsyncSession = Depends(get_session)
) -> list[CommentResponse]:
    rows = (
        await session.scalars(
            select(Comment).where(Comment.video_id == video_id).order_by(Comment.like_count.desc())
        )
    ).all()
    return [
        CommentResponse(
            id=r.id,
            text=r.text,
            author_name=r.author_name,
            like_count=r.like_count,
            intent_label=r.intent_label,
            assigned_timestamp_seconds=r.assigned_timestamp_seconds,
        )
        for r in rows
    ]


@router.get("/videos/{video_id}/graph", response_model=GraphResponse)
async def graph(video_id: UUID, session: AsyncSession = Depends(get_session)) -> GraphResponse:
    nodes = (
        await session.scalars(select(SemanticNode).where(SemanticNode.video_id == video_id))
    ).all()
    edges = (
        await session.scalars(select(SemanticEdge).where(SemanticEdge.video_id == video_id))
    ).all()
    return GraphResponse(
        nodes=[
            GraphNodeResponse(
                id=n.id,
                type=n.node_type,
                label=n.label,
                summary=n.summary,
                start_time=n.start_time,
                importance_score=n.importance_score,
                x=n.x,
                y=n.y,
                source_ids=n.source_ids,
            )
            for n in nodes
        ],
        edges=[
            GraphEdgeResponse(
                id=e.id,
                source=e.source_node_id,
                target=e.target_node_id,
                type=e.edge_type,
                weight=e.weight,
            )
            for e in edges
        ],
    )


@router.post("/videos/{video_id}/ask", response_model=AskResponse)
async def ask(
    video_id: UUID, payload: AskRequest, session: AsyncSession = Depends(get_session)
) -> AskResponse:
    if not await session.get(Video, video_id):
        raise missing("Video")
    retrieved = await retrieve_evidence(session, video_id, payload.query)
    if not retrieved:
        raise HTTPException(status_code=409, detail="Video evidence is not ready yet.")
    evidence = [
        Evidence(
            source_type=item.source_type,
            source_id=item.source_id,
            start_time=item.start_time,
            end_time=item.end_time,
            text=item.text,
            score=item.score,
        )
        for item in retrieved
    ]
    answer = await get_analysis_provider(get_settings().llm_provider).answer(
        payload.query, retrieved
    )
    return AskResponse(answer_markdown=answer, evidence=evidence)


def report_response(report: AnalysisReport) -> ReportResponse:
    return ReportResponse(
        id=report.id,
        report_type=report.report_type,
        title=report.title,
        body_markdown=report.body_markdown,
        created_at=report.created_at,
    )


@router.get("/videos/{video_id}/reports", response_model=ReportsResponse)
async def reports(video_id: UUID, session: AsyncSession = Depends(get_session)) -> ReportsResponse:
    if not await session.get(Video, video_id):
        raise missing("Video")
    rows = (
        await session.scalars(
            select(AnalysisReport)
            .where(AnalysisReport.video_id == video_id)
            .order_by(AnalysisReport.created_at.desc())
        )
    ).all()
    return ReportsResponse(reports=[report_response(row) for row in rows])


@router.post("/videos/{video_id}/reports", response_model=ReportResponse, status_code=201)
async def generate_report(
    video_id: UUID, payload: GenerateReportRequest, session: AsyncSession = Depends(get_session)
) -> ReportResponse:
    if not await session.get(Video, video_id):
        raise missing("Video")
    nodes = (
        await session.scalars(
            select(SemanticNode)
            .where(SemanticNode.video_id == video_id)
            .order_by(SemanticNode.importance_score.desc())
        )
    ).all()
    if not nodes:
        raise HTTPException(status_code=409, detail="Video evidence is not ready yet.")
    report_query = (
        f"Create the {payload.report_type.replace('_', ' ')} report for this video. "
        "Organize the result as concise Markdown and cite every substantive claim."
    )
    retrieved = await retrieve_evidence(session, video_id, report_query, limit=12)
    body = await get_analysis_provider(get_settings().llm_provider).answer(
        report_query, retrieved
    )
    report = AnalysisReport(
        video_id=video_id,
        report_type=payload.report_type,
        title=f"{payload.report_type.replace('_', ' ').title()} report",
        body_markdown=body,
        source_node_ids=[str(node.id) for node in nodes[:4]],
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)
    return report_response(report)


@router.post("/videos/{video_id}/exports/markdown", response_model=ExportResponse)
async def export_markdown(
    video_id: UUID, session: AsyncSession = Depends(get_session)
) -> ExportResponse:
    video = await session.get(Video, video_id)
    if not video:
        raise missing("Video")
    reports = (
        await session.scalars(
            select(AnalysisReport)
            .where(AnalysisReport.video_id == video_id)
            .order_by(AnalysisReport.created_at.desc())
        )
    ).all()
    report_content = "\n\n".join(report.body_markdown for report in reports)
    fallback_content = "## Summary\n\nThis export is grounded in the processed evidence."
    content = f"# {video.title or 'Video analysis'}\n\n{report_content or fallback_content}\n"
    saved_export = SavedExport(video_id=video_id, export_format="markdown", content=content)
    session.add(saved_export)
    await session.commit()
    return ExportResponse(export_id=saved_export.id, markdown=content)
