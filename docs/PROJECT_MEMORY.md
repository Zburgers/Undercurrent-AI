# Project Memory

## Current State

A Dockerized v1 slice is runnable. The Next.js intake page creates a persisted, compliance-mode-aware video ingestion job; FastStream/Redis dispatches provider-independent workers; Postgres stores canonical job/evidence/graph/report/export state; Qdrant stores rebuildable named-vector points; and the dashboard renders the graph, timeline, community signals, evidence-backed answers, reports, and Markdown exports.

The local stack uses non-conflicting host ports: frontend 13000, API 18000, Postgres 15432, Redis 16379, MinIO 19000/19001, and Qdrant 6333/6334.

## Architecture Decisions

* Postgres is the canonical database; Qdrant is retrieval-only and Redis/FastStream is event transport-only.
* The product handles a single YouTube video at a time with `local_research` and download-free `official_api_only` paths. Mock remains the safe keyless default.
* External analysis supports OpenAI, Anthropic, Gemini, OpenRouter (including `openrouter/free`), local, and arbitrary OpenAI-compatible endpoints through one evidence-only contract.

## Last Working Commands

* `git init -b main`
* `git checkout -b feat/video-intelligence-v1`
* `git status --short --branch`
* `docker compose up --build -d`
* `docker compose exec -T api pytest`
* `curl -sS -X POST http://localhost:18000/api/videos -H "Content-Type: application/json" -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'

## Known Issues

* The starting directory was empty; there was no existing Git repository or application code.
* The heavy BGE-M3/SigLIP/DINOv2 inference adapters are not installed; the model registry currently supplies deterministic development vectors while retaining named-vector dimensions.
* Alembic revisions `0001_initial` and `0002_ingestion_mode` are live. API startup runs migrations; workers wait for API health.
* Mock worker stages use database claims and commit output plus terminal-step status in one transaction. Stale running claims can be recovered after the configured timeout.
* Worker orchestration is separated through `StageProvider`; installed providers are `mock`, `local_research`, and `youtube_official`, with `auto` selecting from the persisted compliance mode.
* `/ask` fuses Qdrant candidates with canonical Postgres transcript/OCR/comment rows and falls back to lexical/quality/temporal retrieval if Qdrant is unavailable.

## Next Recommended Tasks

1. Add optional heavyweight BGE-M3, SigLIP, and DINOv2 runtime packages when target hardware and model storage are selected.
2. Add a first-class user-provided-media upload endpoint if that retained enum mode is promoted into product scope.
3. Exercise credentialed external providers in a private integration environment; keyless CI intentionally uses mocks.

## Important Files

* `docs/TECHNICAL_PRD.md`
* `docs/DECISIONS/ADR-0001-system-architecture.md`
* `CHANGELOG.md`
* `docker-compose.yml`
* `apps/api/app/api/routes.py`
* `apps/api/app/worker/mock_pipeline.py`
* `apps/api/app/worker/pipeline.py`
* `apps/api/app/services/retrieval.py`
* `apps/api/app/services/analysis.py`
* `apps/api/app/services/vector_index.py`
* `apps/api/app/worker/local_research.py`
* `apps/api/app/worker/official_youtube.py`
* `apps/api/alembic/versions/0001_initial.py`
* `apps/web/app/dashboard/[videoId]/page.tsx`
