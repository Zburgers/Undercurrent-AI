# UnderCurrent AI — Agent Guide

## Start here

This is a local-first, single-YouTube-video intelligence dashboard. Read `docs/PROJECT_MEMORY.md` for the current handoff and `docs/TECHNICAL_PRD.md` for the accepted product scope before changing architecture.

The working vertical slice is mock-backed by design: it must run without API keys, media downloads, or model services. Do not present mock retrieval, OCR, embeddings, or reports as real-provider integrations.

## Architecture invariants

- Postgres is canonical. Qdrant is retrieval-only; Redis/FastStream is event transport-only.
- Ingestion state lives in `videos`, `ingestion_jobs`, and `job_steps`. Never make queue delivery authoritative.
- A worker must claim a step before work, persist its output and mark the step complete in the same database transaction, and only then continue. Preserve this ordering when replacing mock stages.
- Source evidence needs timestamps and source IDs. Do not create graph nodes or answers that cannot point back to evidence.
- Keep ingestion compliance-aware. Validate only supported YouTube URLs; do not add arbitrary download behavior.

## Repository map

- `apps/api/app/api/routes.py` — HTTP and SSE API.
- `apps/api/app/services/jobs.py` — idempotent job creation and worker step state machine.
- `apps/api/app/worker/mock_pipeline.py` — deterministic end-to-end fixture pipeline.
- `apps/api/app/models/entities.py` — SQLAlchemy schema.
- `apps/api/alembic/versions/0001_initial.py` — complete initial migration; it also adopts the original startup-created dev schema without deleting data.
- `apps/web/app/` — Next.js App Router UI.
- `apps/web/lib/api.ts` — typed browser API client.

## Local workflow

Use the Docker stack rather than relying on host Python or Node tooling:

```sh
docker compose up --build -d
docker compose exec -T api pytest
docker compose exec -T api ruff check .
docker compose exec -T api alembic current
docker compose logs -f api worker
```

The frontend is at `http://localhost:13000`; the API is at `http://localhost:18000`. API startup runs `alembic upgrade head`; the worker waits for API health, so do not restore `Base.metadata.create_all()` in application startup.

`next build` performs frontend type-checking. The existing `npm run lint` script needs an explicit ESLint configuration before it can run non-interactively with Next 15.

## Change discipline

- Preserve uncommitted user changes and inspect `git status --short` before editing.
- Use `apply_patch` for source edits. Do not commit `.env`, generated data, model files, or storage volumes.
- Add or update an Alembic migration for every relational schema change. Validate both `alembic upgrade head --sql` and a live `alembic upgrade head` against the Compose database.
- Keep `docs/PROJECT_MEMORY.md` and `CHANGELOG.md` accurate after a substantial slice.
- Verify the live happy path after backend changes: submit a supported URL, wait for `ready`, then read graph, reports, ask, export, and SSE endpoints.

## Current boundary and next priority

The current schema, migration ownership, idempotent mock lifecycle, reports, exports, and dashboard report tabs are implemented and working. The next large slice is replacing deterministic stage bodies with compliance-aware provider adapters for metadata/captions/comments/frames/OCR/embeddings/Qdrant, while preserving the invariants above.
