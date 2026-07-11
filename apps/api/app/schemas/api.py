from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import IngestionMode


class CreateVideoRequest(BaseModel):
    url: str = Field(min_length=10, max_length=2048)
    ingestion_mode: IngestionMode = IngestionMode.LOCAL_RESEARCH


class CreateVideoResponse(BaseModel):
    video_id: UUID
    job_id: UUID
    status: str


class VideoResponse(BaseModel):
    id: UUID
    title: str | None
    channel_name: str | None
    duration_seconds: float | None
    thumbnail_url: str | None
    status: str


class JobStepResponse(BaseModel):
    step_name: str
    status: str
    attempt_count: int


class JobResponse(BaseModel):
    id: UUID
    video_id: UUID
    ingestion_mode: str
    status: str
    current_step: str | None
    progress_percent: float
    error_message: str | None
    steps: list[JobStepResponse]


class TranscriptResponse(BaseModel):
    id: UUID
    start_time: float
    end_time: float
    text: str


class KeyframeResponse(BaseModel):
    id: UUID
    timestamp_seconds: float
    frame_path: str


class CommentResponse(BaseModel):
    id: UUID
    text: str
    author_name: str | None
    like_count: int
    intent_label: str | None
    assigned_timestamp_seconds: float | None


class GraphNodeResponse(BaseModel):
    id: UUID
    type: str
    label: str
    summary: str | None
    start_time: float | None
    importance_score: float
    x: float | None
    y: float | None
    source_ids: list | None


class GraphEdgeResponse(BaseModel):
    id: UUID
    source: UUID
    target: UUID
    type: str
    weight: float


class GraphResponse(BaseModel):
    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]


class AskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    mode: str = "auto"


class Evidence(BaseModel):
    source_type: str
    source_id: UUID
    start_time: float | None
    end_time: float | None
    text: str
    score: float


class AskResponse(BaseModel):
    answer_markdown: str
    evidence: list[Evidence]


class ReportResponse(BaseModel):
    id: UUID
    report_type: str
    title: str
    body_markdown: str
    created_at: datetime


class ReportsResponse(BaseModel):
    reports: list[ReportResponse]


class GenerateReportRequest(BaseModel):
    report_type: str = "summary"


class ExportResponse(BaseModel):
    export_id: UUID
    markdown: str
