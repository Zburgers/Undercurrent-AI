# Project Memory

## Current State

A Dockerized vertical slice is runnable. The Next.js intake page creates a persisted video ingestion job; FastStream/Redis dispatches a deterministic mock worker; Postgres stores job state, transcript segments, comments, keyframes, and semantic graph data; the dashboard renders the graph, timeline, community signals, evidence-backed answer, and Markdown export.

The local stack uses non-conflicting host ports: frontend 13000, API 18000, Postgres 15432, Redis 16379, MinIO 19000/19001, and Qdrant 6333/6334.

## Architecture Decisions

* Postgres is the canonical database; Qdrant is retrieval-only and Redis/FastStream is event transport-only.
* The product handles a single YouTube video at a time and begins with a compliance-aware `local_research` ingestion mode.
* The first working implementation will use deterministic mock ingestion so the dashboard works locally and in tests without external keys or video downloads.

## Last Working Commands

* `git init -b main`
* `git checkout -b feat/video-intelligence-v1`
* `git status --short --branch`
* `docker compose up --build -d`
* `docker compose exec -T api pytest`
* `curl -sS -X POST http://localhost:18000/api/videos -H "Content-Type: application/json" -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'

## Known Issues

* The starting directory was empty; there was no existing Git repository or application code.
* Real yt-dlp, FFmpeg, model inference, OCR, Qdrant indexing, and hosted LLM integrations are not yet implemented.
* Alembic is scaffolded; the initial schema is currently created at API startup and needs a generated initial migration.
* The mock pipeline marks stages complete before final output persistence, so production idempotency semantics need hardening.

## Next Recommended Tasks

1. Generate the complete Alembic initial migration and move schema creation out of API startup.
2. Implement the real compliance-aware metadata, captions, comments, frame, OCR, embedding, and Qdrant adapters.
3. Add missing relational entities, full API coverage, API integration tests, and frontend component tests.
4. Harden worker step transitions so output persistence precedes terminal completion.

## Important Files

* `docs/TECHNICAL_PRD.md`
* `docs/DECISIONS/ADR-0001-system-architecture.md`
* `CHANGELOG.md`
* `docker-compose.yml`
* `apps/api/app/api/routes.py`
* `apps/api/app/worker/mock_pipeline.py`
* `apps/web/app/dashboard/[videoId]/page.tsx`
