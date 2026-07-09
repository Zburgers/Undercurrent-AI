import asyncio
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from app.core.enums import JobStatus, REQUIRED_STEPS
from app.db.session import SessionLocal
from app.models import Comment, IngestionJob, Keyframe, SemanticEdge, SemanticNode, TranscriptSegment, Video
from app.services.jobs import complete_step


async def run_mock_pipeline(job_id: UUID) -> None:
    """Populate deterministic evidence when external providers are intentionally not configured."""
    async with SessionLocal() as session:
        job = await session.get(IngestionJob, job_id)
        if job is None or job.status in {JobStatus.READY.value, JobStatus.PARTIAL_READY.value}:
            return
        video = await session.get(Video, job.video_id)
        if video is None:
            return

        for step_name in REQUIRED_STEPS:
            did_work = await complete_step(session, job, step_name)
            if not did_work:
                continue
            if step_name == "metadata_fetch":
                video.title = f"YouTube analysis: {video.external_video_id}"
                video.channel_name = "Mock research channel"
                video.duration_seconds = 612
                video.thumbnail_url = f"https://i.ytimg.com/vi/{video.external_video_id}/hqdefault.jpg"
                await session.commit()
            elif step_name == "transcript_process":
                session.add_all([
                    TranscriptSegment(video_id=video.id, start_time=0, end_time=90, text="The video frames the problem: turning long-form media into searchable, timestamped evidence."),
                    TranscriptSegment(video_id=video.id, start_time=80, end_time=180, text="A resilient pipeline keeps Postgres as truth and treats queues as delivery mechanisms, not databases."),
                    TranscriptSegment(video_id=video.id, start_time=170, end_time=270, text="The speaker explains how transcript, OCR, and comments form complementary evidence streams."),
                ])
                await session.commit()
            elif step_name == "comments_process":
                session.add_all([
                    Comment(video_id=video.id, author_name="Avery", text="2:10 Can this recover if Redis delivers an event twice?", like_count=42, intent_label="question", assigned_timestamp_seconds=130, quality_score=.95),
                    Comment(video_id=video.id, author_name="Riley", text="The database-as-truth point finally made job retries click for me.", like_count=27, intent_label="praise", assigned_timestamp_seconds=145, quality_score=.74),
                    Comment(video_id=video.id, author_name="Sam", text="Would love an example of the Qdrant payload structure.", like_count=18, intent_label="request", assigned_timestamp_seconds=210, quality_score=.82),
                ])
                await session.commit()
            elif step_name == "frames_extract":
                session.add_all([
                    Keyframe(video_id=video.id, timestamp_seconds=42, frame_path=f"videos/{video.id}/frames/kept/42.jpg"),
                    Keyframe(video_id=video.id, timestamp_seconds=128, frame_path=f"videos/{video.id}/frames/kept/128.jpg"),
                    Keyframe(video_id=video.id, timestamp_seconds=206, frame_path=f"videos/{video.id}/frames/kept/206.jpg"),
                ])
                await session.commit()
            elif step_name == "semantic_graph":
                nodes = [
                    SemanticNode(video_id=video.id, node_type="concept", label="Timestamped evidence", summary="The system anchors insights to precise source windows.", start_time=42, end_time=90, importance_score=.92, x=-190, y=-40, source_ids=[]),
                    SemanticNode(video_id=video.id, node_type="architecture", label="Idempotent worker", summary="A worker can safely retry because state lives in Postgres.", start_time=128, end_time=180, importance_score=.98, x=40, y=-110, source_ids=[]),
                    SemanticNode(video_id=video.id, node_type="comment_cluster", label="Retry questions", summary="Viewers ask how duplicate queue delivery is handled.", start_time=130, end_time=160, importance_score=.8, x=220, y=35, source_ids=[]),
                    SemanticNode(video_id=video.id, node_type="visual_moment", label="Multimodal retrieval", summary="The visual pipeline joins transcript, OCR, and image evidence.", start_time=206, end_time=250, importance_score=.76, x=-40, y=150, source_ids=[]),
                ]
                session.add_all(nodes)
                await session.flush()
                session.add_all([
                    SemanticEdge(video_id=video.id, source_node_id=nodes[0].id, target_node_id=nodes[1].id, edge_type="explains", weight=.9, evidence={}),
                    SemanticEdge(video_id=video.id, source_node_id=nodes[1].id, target_node_id=nodes[2].id, edge_type="commented_about", weight=.8, evidence={}),
                    SemanticEdge(video_id=video.id, source_node_id=nodes[1].id, target_node_id=nodes[3].id, edge_type="part_of", weight=.7, evidence={}),
                ])
                await session.commit()
            await asyncio.sleep(.12)

        job.status = JobStatus.READY.value
        job.progress_percent = 100
        job.finished_at = datetime.now(timezone.utc)
        video.status = JobStatus.READY.value
        await session.commit()
