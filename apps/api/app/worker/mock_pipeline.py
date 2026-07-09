import asyncio
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from app.core.enums import JobStatus, REQUIRED_STEPS, StepStatus
from app.db.session import SessionLocal
from app.models import (
    AnalysisReport,
    Comment,
    CommentCluster,
    IngestionJob,
    JobStep,
    Keyframe,
    OcrSegment,
    SemanticEdge,
    SemanticNode,
    TranscriptSegment,
    Video,
)
from app.services.jobs import claim_step, complete_claimed_step, fail_claimed_step


async def run_mock_pipeline(job_id: UUID) -> None:
    """Populate deterministic evidence, committing each stage's data and completion together."""
    for step_name in REQUIRED_STEPS:
        async with SessionLocal.begin() as session:
            claimed = await claim_step(session, job_id, step_name)
        if not claimed:
            async with SessionLocal() as session:
                step = await session.scalar(
                    select(JobStep.status).where(
                        JobStep.job_id == job_id, JobStep.step_name == step_name
                    )
                )
            if step == StepStatus.COMPLETE.value:
                continue
            return

        try:
            async with SessionLocal.begin() as session:
                job = await session.scalar(
                    select(IngestionJob).where(IngestionJob.id == job_id).with_for_update()
                )
                if job is None:
                    return
                video = await session.get(Video, job.video_id)
                if video is None:
                    raise RuntimeError("Video does not exist")
                await _persist_mock_stage(session, video, step_name)
                await complete_claimed_step(session, job, step_name)
        except Exception as error:
            async with SessionLocal.begin() as session:
                await fail_claimed_step(session, job_id, step_name, str(error))
            return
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
        if statuses and all(status == StepStatus.COMPLETE.value for status in statuses):
            job.status = JobStatus.READY.value
            job.progress_percent = 100
            job.finished_at = datetime.now(timezone.utc)
            video = await session.get(Video, job.video_id)
            if video is not None:
                video.status = JobStatus.READY.value


async def _persist_mock_stage(session, video: Video, step_name: str) -> None:
    if step_name == "metadata_fetch":
        video.title = f"YouTube analysis: {video.external_video_id}"
        video.channel_name = "Mock research channel"
        video.duration_seconds = 612
        video.thumbnail_url = f"https://i.ytimg.com/vi/{video.external_video_id}/hqdefault.jpg"
    elif step_name == "transcript_process":
        session.add_all(
            [
                TranscriptSegment(
                    video_id=video.id,
                    start_time=0,
                    end_time=90,
                    text="The video frames the problem: turning long-form media into searchable, timestamped evidence.",
                ),
                TranscriptSegment(
                    video_id=video.id,
                    start_time=80,
                    end_time=180,
                    text="A resilient pipeline keeps Postgres as truth and treats queues as delivery mechanisms, not databases.",
                ),
                TranscriptSegment(
                    video_id=video.id,
                    start_time=170,
                    end_time=270,
                    text="The speaker explains how transcript, OCR, and comments form complementary evidence streams.",
                ),
            ]
        )
    elif step_name == "comments_process":
        session.add_all(
            [
                Comment(
                    video_id=video.id,
                    author_name="Avery",
                    text="2:10 Can this recover if Redis delivers an event twice?",
                    like_count=42,
                    intent_label="question",
                    explicit_timestamp_seconds=130,
                    assigned_timestamp_seconds=130,
                    quality_score=0.95,
                ),
                Comment(
                    video_id=video.id,
                    author_name="Riley",
                    text="The database-as-truth point finally made job retries click for me.",
                    like_count=27,
                    intent_label="praise",
                    assigned_timestamp_seconds=145,
                    quality_score=0.74,
                ),
                Comment(
                    video_id=video.id,
                    author_name="Sam",
                    text="Would love an example of the Qdrant payload structure.",
                    like_count=18,
                    intent_label="request",
                    assigned_timestamp_seconds=210,
                    quality_score=0.82,
                ),
            ]
        )
    elif step_name == "frames_extract":
        session.add_all(
            [
                Keyframe(
                    video_id=video.id,
                    timestamp_seconds=42,
                    frame_path=f"videos/{video.id}/frames/kept/42.jpg",
                ),
                Keyframe(
                    video_id=video.id,
                    timestamp_seconds=128,
                    frame_path=f"videos/{video.id}/frames/kept/128.jpg",
                ),
                Keyframe(
                    video_id=video.id,
                    timestamp_seconds=206,
                    frame_path=f"videos/{video.id}/frames/kept/206.jpg",
                ),
            ]
        )
    elif step_name == "ocr_extract":
        frames = (
            await session.scalars(
                select(Keyframe)
                .where(Keyframe.video_id == video.id)
                .order_by(Keyframe.timestamp_seconds)
            )
        ).all()
        session.add_all(
            [
                OcrSegment(
                    keyframe_id=frame.id,
                    text=text,
                    confidence=0.98,
                    bounding_box={"x": 0, "y": 0, "width": 1280, "height": 720},
                )
                for frame, text in zip(
                    frames,
                    [
                        "Evidence should remain timestamped",
                        "Postgres is the source of truth",
                        "Fuse transcript, OCR, and comments",
                    ],
                )
            ]
        )
    elif step_name == "comment_cluster":
        comments = (
            await session.scalars(
                select(Comment)
                .where(Comment.video_id == video.id)
                .order_by(Comment.like_count.desc())
            )
        ).all()
        session.add(
            CommentCluster(
                video_id=video.id,
                label="Reliability questions",
                summary="Viewers want to understand safe retries and duplicate delivery.",
                comment_ids=[str(comment.id) for comment in comments[:2]],
                quality_score=0.85,
            )
        )
    elif step_name == "semantic_graph":
        segments = (
            await session.scalars(
                select(TranscriptSegment)
                .where(TranscriptSegment.video_id == video.id)
                .order_by(TranscriptSegment.start_time)
            )
        ).all()
        comments = (
            await session.scalars(
                select(Comment)
                .where(Comment.video_id == video.id)
                .order_by(Comment.like_count.desc())
            )
        ).all()
        nodes = [
            SemanticNode(
                video_id=video.id,
                node_type="concept",
                label="Timestamped evidence",
                summary="The system anchors insights to precise source windows.",
                start_time=42,
                end_time=90,
                importance_score=0.92,
                x=-190,
                y=-40,
                source_ids=[str(segments[0].id)],
            ),
            SemanticNode(
                video_id=video.id,
                node_type="architecture",
                label="Idempotent worker",
                summary="A worker can safely retry because state lives in Postgres.",
                start_time=128,
                end_time=180,
                importance_score=0.98,
                x=40,
                y=-110,
                source_ids=[str(segments[1].id)],
            ),
            SemanticNode(
                video_id=video.id,
                node_type="comment_cluster",
                label="Retry questions",
                summary="Viewers ask how duplicate queue delivery is handled.",
                start_time=130,
                end_time=160,
                importance_score=0.8,
                x=220,
                y=35,
                source_ids=[str(comments[0].id)],
            ),
            SemanticNode(
                video_id=video.id,
                node_type="visual_moment",
                label="Multimodal retrieval",
                summary="The visual pipeline joins transcript, OCR, and image evidence.",
                start_time=206,
                end_time=250,
                importance_score=0.76,
                x=-40,
                y=150,
                source_ids=[str(segments[2].id)],
            ),
        ]
        session.add_all(nodes)
        await session.flush()
        session.add_all(
            [
                SemanticEdge(
                    video_id=video.id,
                    source_node_id=nodes[0].id,
                    target_node_id=nodes[1].id,
                    edge_type="explains",
                    weight=0.9,
                    evidence={"source_ids": nodes[1].source_ids},
                ),
                SemanticEdge(
                    video_id=video.id,
                    source_node_id=nodes[1].id,
                    target_node_id=nodes[2].id,
                    edge_type="commented_about",
                    weight=0.8,
                    evidence={"source_ids": nodes[2].source_ids},
                ),
                SemanticEdge(
                    video_id=video.id,
                    source_node_id=nodes[1].id,
                    target_node_id=nodes[3].id,
                    edge_type="part_of",
                    weight=0.7,
                    evidence={"source_ids": nodes[3].source_ids},
                ),
            ]
        )
    elif step_name == "analysis_generate":
        nodes = (
            await session.scalars(
                select(SemanticNode)
                .where(SemanticNode.video_id == video.id)
                .order_by(SemanticNode.importance_score.desc())
            )
        ).all()
        session.add(
            AnalysisReport(
                video_id=video.id,
                report_type="summary",
                title="Evidence-grounded summary",
                body_markdown="## Core takeaway\n\nTreat each stream as timestamped evidence and persist job state before publishing the next event.\n\n- **0:42** — evidence is useful when it can be revisited.\n- **2:08** — Postgres makes retries safe.\n- **3:26** — transcript, OCR, and comments improve retrieval together.",
                source_node_ids=[str(node.id) for node in nodes[:3]],
            )
        )
