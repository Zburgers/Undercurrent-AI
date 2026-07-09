# Project Memory

## Current State

Repository initialized on `feat/video-intelligence-v1`. The technical PRD and project records are in place; implementation has not yet started.

## Architecture Decisions

* Postgres is the canonical database; Qdrant is retrieval-only and Redis/FastStream is event transport-only.
* The product handles a single YouTube video at a time and begins with a compliance-aware `local_research` ingestion mode.
* The first working implementation will use deterministic mock ingestion so the dashboard works locally and in tests without external keys or video downloads.

## Last Working Commands

* `git init -b main`
* `git checkout -b feat/video-intelligence-v1`
* `git status --short --branch`

## Known Issues

* The starting directory was empty; there was no existing Git repository or application code.
* Real yt-dlp, FFmpeg, model inference, and hosted LLM integrations are not yet implemented.

## Next Recommended Tasks

1. Scaffold Compose, API, worker, web, and the testable mock job flow.
2. Add SQLAlchemy models/Alembic and replace temporary persistence with Postgres.
3. Implement real ingestion adapters behind the established interfaces.

## Important Files

* `docs/TECHNICAL_PRD.md`
* `docs/DECISIONS/ADR-0001-system-architecture.md`
* `CHANGELOG.md`
