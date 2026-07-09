# UnderCurrent AI Technical PRD

## Product

UnderCurrent AI is a local-first intelligence dashboard for one YouTube video at a time. It turns a submitted URL into a timestamp-grounded semantic map of transcript ideas, visual moments, OCR evidence, comment communities, and evidence-backed AI analysis. It is not a generic video chat interface.

## v1 scope

V1 supports YouTube URL intake, persisted job-based ingestion, transcript and comment processing, sampled keyframes and OCR, text and visual embedding abstractions, Qdrant indexing, semantic graph and timeline APIs, evidence-grounded analysis, Markdown export, a Next.js dashboard, and Docker Compose local orchestration. It explicitly excludes channel/playlist ingestion, collaboration, payments, authentication, SaaS deployment, mobile, live streams, and multi-video graph memory. Record any out-of-scope proposal in `docs/FUTURE_IDEAS.md`.

## Architecture

* **Next.js App Router**: intake, job-status, dashboard, library, and settings views.
* **FastAPI**: canonical HTTP/SSE API for videos, jobs, graph data, retrieval, reports, and exports.
* **Postgres**: system of record, accessed through SQLAlchemy 2.x and migrated through Alembic.
* **Redis + FastStream**: event transport only. Worker stages read and update Postgres so duplicate events safely no-op.
* **Qdrant**: retrieval index only. One `video_nodes` collection uses named vectors `text_dense`, `text_sparse`, `image_text`, `image_visual`, and `visual_dedupe`; dimensions must come from the active model registry, never hardcoded.
* **MinIO**: controlled object storage for media and frames only.

Postgres is the source of truth. Qdrant must never be canonical and Redis must never hold authoritative job state.

## Services

`docker compose up --build` starts `frontend` (3000), `api` (8000), `worker`, Postgres 16 (5432), Redis 7 (6379), Qdrant (6333/6334), and MinIO (9000/9001). API and worker wait for healthy Postgres and Redis. Persistent Compose volumes retain Postgres, Qdrant, and MinIO data across restarts.

## Ingestion and compliance

`IngestionMode` has `local_research`, `official_api_only`, and `user_provided_media`. V1 implements the first mode while retaining the abstraction. Local research may use yt-dlp/FFmpeg where locally permitted, captions where available, and the official YouTube Data API for comments when `YOUTUBE_API_KEY` exists. Official-only ingestion never downloads media. User-provided media can receive full processing.

Only `youtube.com`, `www.youtube.com`, `m.youtube.com`, and `youtu.be` URLs are accepted. Reject localhost, private addresses, file/ftp schemes, and unknown domains. Generated assets are always stored under server-controlled paths.

## Data model

Required relational entities are `videos`, `ingestion_jobs`, `job_steps`, `transcript_segments`, optional `transcript_words`, `keyframes`, `ocr_segments`, `comments`, `comment_clusters`, `semantic_nodes`, `semantic_edges`, `analysis_reports`, and `saved_exports`. Every item is keyed by UUID. Timestamp-bearing source objects retain their original timestamps; semantic graph nodes always retain supporting source IDs and/or timestamp evidence.

## Job lifecycle

Jobs move through `queued`, `running`, `partial_ready`, `ready`, and `failed`; steps use `pending`, `running`, `complete`, `failed`, and `skipped`. Required ordered steps are:

1. `metadata_fetch`
2. `transcript_process`
3. `comments_process`
4. `frames_extract`
5. `frames_dedupe`
6. `ocr_extract`
7. `embeddings_generate`
8. `qdrant_index`
9. `comment_cluster`
10. `semantic_graph`
11. `analysis_generate`

For each delivered event, a worker reads the database step, skips completed work, marks it running, performs idempotent writes, records its outcome, then emits the next event. Non-core stage failures may lead to `partial_ready` with a visible warning.

## Processing rules

Transcript segments target 30-90 seconds with 10-15 seconds overlap, honoring sentence boundaries when practical. Comments detect timestamps such as `5:20`, classify intent (`question`, `confusion`, `bug_or_error`, `praise`, `disagreement`, `request`, `correction`, `resource`, `joke_or_noise`, `spam`, `other`), and receive a quality score. FFmpeg samples candidate frames at two-second intervals, then perceptual and DINOv2 similarity dedupe them. OCR runs on kept frames and is indexed as first-class text.

BGE-M3 provides text dense/sparse vectors, SigLIP provides image-text vectors, and DINOv2 supports visual dedupe/clustering. Qdrant payloads include video ID, node type, source ID, timing, optional text/frame path/label, and quality score.

Comment clusters use text vectors, optional UMAP/HDBSCAN, and a provider-generated label/summary. Semantic nodes represent concepts, visuals, clusters, questions, friction, implementation details, tools, architecture, design patterns, claims, counterclaims, and content opportunities. Edges include temporal, visual, explanatory, contradictory, similarity, and composition relations. Initial x/y layout comes from UMAP when available.

## Retrieval and analysis

Queries embed as text and visual-text, retrieve video-filtered streams, apply rank and temporal fusion, then collect neighboring timeline context. Initial fusion weights are transcript .35, OCR .25, comments .20, visual .15, and quality .05, with `exp(-distance / 30)` boost within 45 seconds. All answers expose evidence objects with source type, ID, timestamps, text, and score.

The LLM provider protocol supports `openai`, `gemini`, `anthropic`, `local`, and `mock`; mock is required for tests. Prompts use only supplied evidence, never invent timestamps/comments/visual claims, state uncertainty, and cite source IDs/timestamps inline. Reports: master summary, learning map, implementation extractor, comment intelligence, and content synthesizer.

## API

* `POST /api/videos` creates a video/job and emits submission.
* `GET /api/videos/{video_id}` returns video status/metadata.
* `GET /api/jobs/{job_id}` returns job and steps.
* `GET /api/jobs/{job_id}/events` streams SSE status.
* `GET /api/videos/{video_id}/transcript`, `/keyframes`, `/comments`, `/graph`, `/reports` provide dashboard data.
* `POST /api/videos/{video_id}/ask`, `/reports`, and `/exports/markdown` create grounded analysis artifacts.

## UX

Pages: `/` intake, `/jobs/[jobId]` processing status, `/dashboard/[videoId]` dashboard, `/library`, `/settings`. The dashboard has a synchronized video/timeline/transcript panel, graph panel, and analysis/evidence/export panel. Clicking timestamp evidence or a graph node jumps the player. Nodes cannot open empty detail states.

## Validation

Backend pytest coverage must include URL validation, job creation/idempotency, segmentation, timestamp parsing, comment labels, frame paths, Qdrant payloads, retrieval fusion, and response schemas. Frontend checks cover form validation, job rendering, graph rendering, node detail, and evidence-to-player sync. Mocked ingestion fixtures avoid a real YouTube dependency in CI.

## Operational requirements

Use structured worker logs containing `job_id`, `video_id`, `step_name`, `attempt`, `duration_ms`, and `status`. Default maximum duration is 7,200 seconds. Do not commit `.env`, local environment files, or generated data/storage/models. Required developer commands are exposed through the Makefile.
