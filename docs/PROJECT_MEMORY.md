# Project Memory

## Current State

A Dockerized vertical slice is runnable. The Next.js intake page creates a persisted video ingestion job; FastStream/Redis dispatches a deterministic mock worker; Postgres stores job state, transcript segments, comments, keyframes, OCR, comment clusters, semantic graph data, reports, and saved exports; the dashboard renders the graph, timeline, community signals, evidence-backed answer, reports, and Markdown export.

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
* The initial Alembic migration is complete and compatible with the original startup-created development schema. API startup runs migrations; workers wait for the API health check.
* Mock worker stages use database claims and commit output plus terminal-step status in one transaction. Stale running claims can be recovered after the configured timeout.

## Next Recommended Tasks

1. Implement the real compliance-aware metadata, captions, comments, frame, OCR, embedding, and Qdrant adapters.
2. Replace mock evidence retrieval and report generation with model-provider adapters while retaining evidence constraints.
3. Add API integration tests and frontend component tests; `npm run lint` still needs an ESLint configuration for Next 15.

## Important Files

* `docs/TECHNICAL_PRD.md`
* `docs/DECISIONS/ADR-0001-system-architecture.md`
* `CHANGELOG.md`
* `docker-compose.yml`
* `apps/api/app/api/routes.py`
* `apps/api/app/worker/mock_pipeline.py`
* `apps/api/alembic/versions/0001_initial.py`
* `apps/web/app/dashboard/[videoId]/page.tsx`
