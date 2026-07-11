from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    AnalysisReport,
    Comment,
    CommentCluster,
    Keyframe,
    OcrSegment,
    SemanticEdge,
    SemanticNode,
    TranscriptSegment,
    Video,
)
from app.providers.local_media import (
    average_hash,
    hash_similarity,
    parse_json3_captions,
    run_command,
    yt_dlp_metadata,
)
from app.providers.youtube import YouTubeDataProvider, explicit_timestamp
from app.services.indexing import index_video_evidence
from app.services.processing import classify_comment, comment_quality, segment_captions


class LocalResearchStageProvider:
    """Opt-in local YouTube research using controlled yt-dlp/FFmpeg/Tesseract paths."""

    async def persist_stage(
        self, session: AsyncSession, video: Video, step_name: str
    ) -> None:
        root = Path(get_settings().storage_root) / "videos" / str(video.id)
        root.mkdir(parents=True, exist_ok=True)
        if step_name == "metadata_fetch":
            await self._metadata(video)
        elif step_name == "transcript_process":
            await self._transcript(session, video, root)
        elif step_name == "comments_process":
            await self._comments(session, video)
        elif step_name == "frames_extract":
            await self._frames(session, video, root)
        elif step_name == "frames_dedupe":
            await self._dedupe(session, video)
        elif step_name == "ocr_extract":
            await self._ocr(session, video)
        elif step_name == "qdrant_index":
            await index_video_evidence(session, video)
        elif step_name == "comment_cluster":
            await self._clusters(session, video)
        elif step_name == "semantic_graph":
            await self._graph(session, video)
        elif step_name == "analysis_generate":
            await self._report(session, video)

    async def _metadata(self, video: Video) -> None:
        payload = await yt_dlp_metadata(video.source_url)
        duration = float(payload.get("duration") or 0)
        if duration > get_settings().max_video_duration_seconds:
            raise ValueError("Video exceeds the configured maximum duration")
        video.title = payload.get("title")
        video.channel_name = payload.get("channel") or payload.get("uploader")
        video.channel_id = payload.get("channel_id")
        video.description = payload.get("description")
        video.duration_seconds = duration or None
        video.thumbnail_url = payload.get("thumbnail")

    async def _transcript(self, session: AsyncSession, video: Video, root: Path) -> None:
        captions = root / "captions"
        captions.mkdir(exist_ok=True)
        template = str(captions / "captions.%(ext)s")
        await run_command(
            "yt-dlp",
            "--skip-download",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "en,en-US,en-GB",
            "--sub-format",
            "json3",
            "-o",
            template,
            video.source_url,
        )
        files = sorted(captions.glob("*.json3"))
        if not files:
            return
        import json

        cues = parse_json3_captions(json.loads(files[0].read_text(encoding="utf-8")))
        session.add_all(
            [
                TranscriptSegment(
                    video_id=video.id,
                    start_time=row.start,
                    end_time=row.end,
                    text=row.text,
                    source="youtube_captions",
                )
                for row in segment_captions(cues)
            ]
        )

    async def _comments(self, session: AsyncSession, video: Video) -> None:
        key = get_settings().youtube_api_key
        if not key:
            return
        rows = await YouTubeDataProvider(key).comments(video.source_url)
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

    async def _frames(self, session: AsyncSession, video: Video, root: Path) -> None:
        media = root / "media.mp4"
        frames = root / "frames"
        frames.mkdir(exist_ok=True)
        await run_command(
            "yt-dlp", "--format", "best[ext=mp4]/best", "--output", str(media), video.source_url
        )
        interval = get_settings().frame_sample_interval_seconds
        await run_command(
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(media),
            "-vf",
            f"fps=1/{interval}",
            "-q:v",
            "3",
            str(frames / "%06d.jpg"),
        )
        session.add_all(
            [
                Keyframe(
                    video_id=video.id,
                    timestamp_seconds=(index - 1) * interval,
                    frame_path=str(path.relative_to(Path(get_settings().storage_root))),
                )
                for index, path in enumerate(sorted(frames.glob("*.jpg")), start=1)
            ]
        )

    async def _dedupe(self, session: AsyncSession, video: Video) -> None:
        rows = (
            await session.scalars(
                select(Keyframe)
                .where(Keyframe.video_id == video.id)
                .order_by(Keyframe.timestamp_seconds)
            )
        ).all()
        previous: int | None = None
        root = Path(get_settings().storage_root)
        for row in rows:
            current = average_hash(root / row.frame_path)
            if previous is not None and hash_similarity(previous, current) >= get_settings().frame_dedupe_threshold:
                row.kept = False
            else:
                previous = current

    async def _ocr(self, session: AsyncSession, video: Video) -> None:
        if not get_settings().ocr_enabled:
            return
        frames = (
            await session.scalars(
                select(Keyframe).where(Keyframe.video_id == video.id, Keyframe.kept.is_(True))
            )
        ).all()
        root = Path(get_settings().storage_root)
        for frame in frames:
            text = (await run_command("tesseract", str(root / frame.frame_path), "stdout")).strip()
            if text:
                session.add(
                    OcrSegment(
                        keyframe_id=frame.id,
                        text=text,
                        confidence=None,
                        bounding_box=None,
                    )
                )

    async def _clusters(self, session: AsyncSession, video: Video) -> None:
        comments = (
            await session.scalars(
                select(Comment)
                .where(Comment.video_id == video.id)
                .order_by(Comment.quality_score.desc())
            )
        ).all()
        by_intent: dict[str, list[Comment]] = {}
        for row in comments:
            by_intent.setdefault(row.intent_label or "other", []).append(row)
        session.add_all(
            [
                CommentCluster(
                    video_id=video.id,
                    label=label.replace("_", " ").title(),
                    summary=f"{len(rows)} viewer comments classified as {label.replace('_', ' ')}.",
                    comment_ids=[str(row.id) for row in rows],
                    quality_score=sum(row.quality_score or 0 for row in rows) / len(rows),
                )
                for label, rows in by_intent.items()
            ]
        )

    async def _graph(self, session: AsyncSession, video: Video) -> None:
        segments = (
            await session.scalars(
                select(TranscriptSegment)
                .where(TranscriptSegment.video_id == video.id)
                .order_by(TranscriptSegment.start_time)
            )
        ).all()
        nodes = [
            SemanticNode(
                video_id=video.id,
                node_type="concept",
                label=(row.text[:68] + "…") if len(row.text) > 68 else row.text,
                summary=row.text,
                start_time=row.start_time,
                end_time=row.end_time,
                importance_score=0.7,
                x=(index % 4) * 180 - 270,
                y=(index // 4) * 130 - 130,
                source_ids=[str(row.id)],
            )
            for index, row in enumerate(segments[:20])
        ]
        session.add_all(nodes)
        await session.flush()
        session.add_all(
            [
                SemanticEdge(
                    video_id=video.id,
                    source_node_id=left.id,
                    target_node_id=right.id,
                    edge_type="temporal",
                    weight=0.8,
                    evidence={"source_ids": right.source_ids},
                )
                for left, right in zip(nodes, nodes[1:])
            ]
        )

    async def _report(self, session: AsyncSession, video: Video) -> None:
        nodes = (
            await session.scalars(select(SemanticNode).where(SemanticNode.video_id == video.id))
        ).all()
        session.add(
            AnalysisReport(
                video_id=video.id,
                report_type="summary",
                title="Local research evidence summary",
                body_markdown="## Processed evidence\n\n"
                + "\n".join(
                    f"- **{node.start_time or 0:.0f}s** — {node.summary}" for node in nodes[:10]
                ),
                source_node_ids=[str(node.id) for node in nodes[:10]],
            )
        )
