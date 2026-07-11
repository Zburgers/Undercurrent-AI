import math
import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Comment, Keyframe, OcrSegment, TranscriptSegment
from app.core.config import get_settings
from app.services.embeddings import get_embedding_provider
from app.services.vector_index import QdrantIndex

TOKEN_RE = re.compile(r"[a-z0-9]+")
STREAM_WEIGHTS = {"transcript_segment": 0.35, "ocr_segment": 0.25, "comment": 0.20}


@dataclass(frozen=True)
class RetrievedEvidence:
    source_type: str
    source_id: UUID
    start_time: float | None
    end_time: float | None
    text: str
    score: float


def _tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower()))


def fusion_score(
    query: str,
    text: str,
    source_type: str,
    quality: float = 0,
    timestamp: float | None = None,
    focus_timestamp: float | None = None,
) -> float:
    query_tokens = _tokens(query)
    overlap = len(query_tokens & _tokens(text)) / max(1, len(query_tokens))
    temporal = 0.0
    if timestamp is not None and focus_timestamp is not None:
        distance = abs(timestamp - focus_timestamp)
        if distance <= 45:
            temporal = math.exp(-distance / 30) * 0.15
    return round(STREAM_WEIGHTS[source_type] * overlap + 0.05 * quality + temporal, 6)


async def retrieve_evidence(
    session: AsyncSession,
    video_id: UUID,
    query: str,
    *,
    limit: int = 8,
    focus_timestamp: float | None = None,
) -> list[RetrievedEvidence]:
    """Rank canonical evidence locally; vector providers may replace candidate generation."""
    vector_scores: dict[str, float] = {}
    settings = get_settings()
    try:
        embeddings = get_embedding_provider(
            settings.embedding_provider, settings.mock_embedding_dimension
        )
        vector_rows = await QdrantIndex(
            settings.qdrant_url, settings.qdrant_collection, embeddings
        ).search(video_id, query, limit=max(limit * 2, 12))
        vector_scores = {
            str(row.get("payload", {}).get("source_id")): float(row.get("score", 0))
            for row in vector_rows
        }
    except Exception:
        # Postgres remains canonical and lexical fusion keeps retrieval available if the
        # derived Qdrant index is absent or temporarily unavailable.
        vector_scores = {}

    transcript = (
        await session.scalars(
            select(TranscriptSegment).where(TranscriptSegment.video_id == video_id)
        )
    ).all()
    comments = (
        await session.scalars(select(Comment).where(Comment.video_id == video_id))
    ).all()
    ocr_rows = (
        await session.execute(
            select(OcrSegment, Keyframe)
            .join(Keyframe, OcrSegment.keyframe_id == Keyframe.id)
            .where(Keyframe.video_id == video_id, Keyframe.kept.is_(True))
        )
    ).all()

    results = [
        RetrievedEvidence(
            "transcript_segment",
            row.id,
            row.start_time,
            row.end_time,
            row.text,
            fusion_score(
                query,
                row.text,
                "transcript_segment",
                timestamp=row.start_time,
                focus_timestamp=focus_timestamp,
            ) + 0.4 * STREAM_WEIGHTS["transcript_segment"] * vector_scores.get(str(row.id), 0),
        )
        for row in transcript
    ]
    results.extend(
        RetrievedEvidence(
            "comment",
            row.id,
            row.assigned_timestamp_seconds,
            row.assigned_timestamp_seconds,
            row.text,
            fusion_score(
                query,
                row.text,
                "comment",
                row.quality_score or 0,
                row.assigned_timestamp_seconds,
                focus_timestamp,
            ) + 0.4 * STREAM_WEIGHTS["comment"] * vector_scores.get(str(row.id), 0),
        )
        for row in comments
    )
    results.extend(
        RetrievedEvidence(
            "ocr_segment",
            ocr.id,
            frame.timestamp_seconds,
            frame.timestamp_seconds,
            ocr.text,
            fusion_score(
                query,
                ocr.text,
                "ocr_segment",
                ocr.confidence or 0,
                frame.timestamp_seconds,
                focus_timestamp,
            ) + 0.4 * STREAM_WEIGHTS["ocr_segment"] * vector_scores.get(str(ocr.id), 0),
        )
        for ocr, frame in ocr_rows
    )
    return sorted(results, key=lambda item: (-item.score, str(item.source_id)))[:limit]
