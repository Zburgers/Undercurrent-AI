from enum import Enum


class IngestionMode(str, Enum):
    LOCAL_RESEARCH = "local_research"
    OFFICIAL_API_ONLY = "official_api_only"
    USER_PROVIDED_MEDIA = "user_provided_media"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PARTIAL_READY = "partial_ready"
    READY = "ready"
    FAILED = "failed"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"


REQUIRED_STEPS = (
    "metadata_fetch",
    "transcript_process",
    "comments_process",
    "frames_extract",
    "frames_dedupe",
    "ocr_extract",
    "embeddings_generate",
    "qdrant_index",
    "comment_cluster",
    "semantic_graph",
    "analysis_generate",
)

OPTIONAL_STEPS = {
    "comments_process",
    "frames_extract",
    "frames_dedupe",
    "ocr_extract",
    "embeddings_generate",
    "qdrant_index",
    "comment_cluster",
    "analysis_generate",
}
