# Changelog

## Unreleased

### Added
- Initial UnderCurrent AI v1 technical PRD, project memory, future-ideas register, and architecture decisions.
- Docker Compose topology for frontend, API, worker, Postgres, Redis, Qdrant, and MinIO.
- FastAPI URL intake, persisted job status, SSE, transcript, comments, keyframes, graph, ask, and export endpoints.
- FastStream/Redis worker with deterministic mock ingestion evidence.
- Next.js intake, processing, and semantic dashboard views.
- Initial URL validation tests.

### Changed
- Local exposed ports use an isolated range because defaults were occupied: web 13000, API 18000, Postgres 15432, Redis 16379, MinIO 19000/19001.

### Fixed

### Known Issues
- Real external ingestion, OCR, embeddings, Qdrant indexing, and LLM providers remain mock-backed or unimplemented.
- Alembic has not yet received a generated initial schema migration.
- Worker idempotency needs production-grade transactional step completion.
