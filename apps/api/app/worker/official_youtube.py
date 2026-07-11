import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import AnalysisReport, Comment, CommentCluster, SemanticEdge, SemanticNode, Video
from app.providers.youtube import YouTubeDataProvider, explicit_timestamp
from app.services.indexing import index_video_evidence
from app.services.processing import classify_comment, comment_quality


class OfficialYouTubeStageProvider:
    """YouTube Data API ingestion that never downloads media."""

    def __init__(self) -> None:
        key = get_settings().youtube_api_key
        if not key:
            raise RuntimeError("YOUTUBE_API_KEY is required for INGESTION_PROVIDER=youtube_official")
        self.youtube = YouTubeDataProvider(key)

    async def persist_stage(
        self, session: AsyncSession, video: Video, step_name: str
    ) -> None:
        if step_name == "metadata_fetch":
            metadata = await self.youtube.metadata(video.source_url)
            if metadata.duration_seconds and metadata.duration_seconds > get_settings().max_video_duration_seconds:
                raise ValueError("Video exceeds the configured maximum duration")
            video.title = metadata.title
            video.channel_name = metadata.channel_name
            video.channel_id = metadata.channel_id
            video.description = metadata.description
            video.duration_seconds = metadata.duration_seconds
            video.thumbnail_url = metadata.thumbnail_url
        elif step_name == "comments_process":
            rows = await self.youtube.comments(video.source_url)
            session.add_all(
                [
                    Comment(
                        video_id=video.id,
                        external_comment_id=row.external_id,
                        author_name=row.author_name,
                        text=row.text,
                        like_count=row.like_count,
                        explicit_timestamp_seconds=explicit_timestamp(row.text),
                        assigned_timestamp_seconds=explicit_timestamp(row.text),
                        intent_label=classify_comment(row.text),
                        quality_score=comment_quality(row.text, row.like_count),
                    )
                    for row in rows
                ]
            )
        elif step_name == "qdrant_index":
            await index_video_evidence(session, video)
        elif step_name == "comment_cluster":
            comments = (
                await session.scalars(
                    select(Comment)
                    .where(Comment.video_id == video.id)
                    .order_by(Comment.quality_score.desc())
                )
            ).all()
            if comments:
                session.add(
                    CommentCluster(
                        video_id=video.id,
                        label="Top community signals",
                        summary="Highest-quality questions, requests, and reactions from viewers.",
                        comment_ids=[str(row.id) for row in comments[:20]],
                        quality_score=sum(row.quality_score or 0 for row in comments[:20])
                        / min(20, len(comments)),
                    )
                )
        elif step_name == "semantic_graph":
            await self._semantic_graph(session, video)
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
                    title="Official API evidence summary",
                    body_markdown=(
                        "## Available evidence\n\nThis official-API-only ingestion contains metadata "
                        "and public comment evidence. Media, frames, OCR, and captions were not "
                        "downloaded."
                    ),
                    source_node_ids=[str(node.id) for node in nodes[:10]],
                )
            )
        # The YouTube Data API does not expose caption text or media bytes. Transcript,
        # frame, dedupe, OCR, and embedding generation therefore complete with no output.

    async def _semantic_graph(self, session: AsyncSession, video: Video) -> None:
        comments = (
            await session.scalars(
                select(Comment)
                .where(Comment.video_id == video.id)
                .order_by(Comment.quality_score.desc())
                .limit(12)
            )
        ).all()
        nodes = []
        count = max(len(comments), 1)
        for index, comment in enumerate(comments):
            angle = 2 * math.pi * index / count
            nodes.append(
                SemanticNode(
                    video_id=video.id,
                    node_type=comment.intent_label or "comment",
                    label=(comment.text[:72] + "…") if len(comment.text) > 72 else comment.text,
                    summary=comment.text,
                    start_time=comment.assigned_timestamp_seconds,
                    end_time=comment.assigned_timestamp_seconds,
                    importance_score=comment.quality_score or 0,
                    x=180 * math.cos(angle),
                    y=180 * math.sin(angle),
                    source_ids=[str(comment.id)],
                )
            )
        session.add_all(nodes)
        await session.flush()
        session.add_all(
            [
                SemanticEdge(
                    video_id=video.id,
                    source_node_id=left.id,
                    target_node_id=right.id,
                    edge_type="similarity",
                    weight=0.5,
                    evidence={"source_ids": right.source_ids},
                )
                for left, right in zip(nodes, nodes[1:])
            ]
        )
