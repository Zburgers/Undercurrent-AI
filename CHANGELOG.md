# Changelog

## Unreleased

### Added
- Initial UnderCurrent AI v1 technical PRD, project memory, future-ideas register, and architecture decisions.
- Docker Compose topology for frontend, API, worker, Postgres, Redis, Qdrant, and MinIO.
- FastAPI URL intake, persisted job status, SSE, transcript, comments, keyframes, graph, ask, and export endpoints.
- FastStream/Redis worker with deterministic mock ingestion evidence.
- Next.js intake, processing, and semantic dashboard views.
- Initial URL validation tests.
- Complete Alembic initial schema covering transcript words, OCR, comment clusters, reports, and saved exports.
- Persisted reports and Markdown exports, exposed through report APIs and dashboard tabs.
- Database-backed regression coverage for idempotent job creation and transactional step completion.
- Provider registries for ingestion stages and evidence-grounded analysis, with explicit fail-closed behavior for unconfigured external providers.
- Deterministic transcript/OCR/comment evidence fusion with source weights, quality scoring, and optional temporal proximity boosts.
- Regression tests for provider selection, retrieval fusion, and source-citing mock answers.
- A model registry, deterministic keyless embeddings, and real Qdrant indexing/search with named vectors and timestamp/source payloads.
- Compliance modes persisted on ingestion jobs through Alembic migration `0002_ingestion_mode`.
- Official YouTube Data API metadata/comment ingestion that never downloads media.
- Opt-in local research ingestion using controlled yt-dlp captions/media, FFmpeg frames, perceptual dedupe, and Tesseract OCR.
- Evidence-only OpenAI, Anthropic, Gemini, OpenRouter, local, and arbitrary OpenAI-compatible analysis adapters. OpenRouter defaults to `openrouter/free`.
- HTTP API integration tests, frontend API/component tests, and working non-interactive ESLint/Vitest commands.
- Library and provider-settings pages.

### Changed
- Local exposed ports use an isolated range because defaults were occupied: web 13000, API 18000, Postgres 15432, Redis 16379, MinIO 19000/19001.
- API startup applies migrations and workers wait for API health; mock worker stage output and completion now commit atomically.
- Worker orchestration is provider-independent while retaining the claim-before-work and atomic output-plus-completion transaction invariant.
- The ask endpoint now ranks canonical multimodal evidence and generates answers exclusively from the returned evidence set.
- Optional ingestion failures are persisted as skipped steps and produce `partial_ready`; core failures remain terminal.
- Worker logs now include structured job, video, step, attempt, duration, status, and error fields.

### Fixed

### Known Issues
- BGE-M3, SigLIP, and DINOv2 heavyweight inference remains behind the embedding abstraction; the installed keyless provider uses deterministic development vectors.
- External provider paths require their respective credentials and network availability and are not exercised in keyless CI.
