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

### Changed
- Local exposed ports use an isolated range because defaults were occupied: web 13000, API 18000, Postgres 15432, Redis 16379, MinIO 19000/19001.
- API startup applies migrations and workers wait for API health; mock worker stage output and completion now commit atomically.

### Fixed

### Known Issues
- Real external ingestion, OCR, embeddings, Qdrant indexing, and LLM providers remain mock-backed or unimplemented.
- Frontend lint setup needs an explicit ESLint configuration for Next 15; production build type-checking passes.
