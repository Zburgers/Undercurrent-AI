from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Comment, Keyframe, OcrSegment, TranscriptSegment, Video
from app.services.embeddings import get_embedding_provider
from app.services.vector_index import QdrantIndex, VectorDocument


async def index_video_evidence(session: AsyncSession, video: Video) -> None:
    settings = get_settings()
    embeddings = get_embedding_provider(
        settings.embedding_provider, settings.mock_embedding_dimension
    )
    index = QdrantIndex(settings.qdrant_url, settings.qdrant_collection, embeddings)
    transcript = (
        await session.scalars(
            select(TranscriptSegment).where(TranscriptSegment.video_id == video.id)
        )
    ).all()
    comments = (
        await session.scalars(select(Comment).where(Comment.video_id == video.id))
    ).all()
    ocr_rows = (
        await session.execute(
            select(OcrSegment, Keyframe)
            .join(Keyframe, OcrSegment.keyframe_id == Keyframe.id)
            .where(Keyframe.video_id == video.id, Keyframe.kept.is_(True))
        )
    ).all()
    documents = [
        VectorDocument(
            row.id, video.id, "transcript_segment", row.id, row.text, row.start_time, row.end_time
        )
        for row in transcript
    ]
    documents.extend(
        VectorDocument(
            row.id,
            video.id,
            "comment",
            row.id,
            row.text,
            row.assigned_timestamp_seconds,
            row.assigned_timestamp_seconds,
            quality_score=row.quality_score,
        )
        for row in comments
    )
    documents.extend(
        VectorDocument(
            ocr.id,
            video.id,
            "ocr_segment",
            ocr.id,
            ocr.text,
            frame.timestamp_seconds,
            frame.timestamp_seconds,
            frame_path=frame.frame_path,
            quality_score=ocr.confidence,
        )
        for ocr, frame in ocr_rows
    )
    await index.upsert(documents)
    for row in transcript:
        row.qdrant_point_id = row.id
    for ocr, _ in ocr_rows:
        ocr.qdrant_point_id = ocr.id
