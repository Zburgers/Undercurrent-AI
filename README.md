# UnderCurrent AI

Local-first, one-video YouTube intelligence dashboard.

## Run

```sh
cp .env.example .env
docker compose up --build
```

Open `http://localhost:13000`, submit a YouTube URL, and follow the job to the dashboard. The default uses deterministic mock evidence, embeddings, and analysis, so it is runnable without API keys.

## Provider modes

- `INGESTION_PROVIDER=mock` — keyless deterministic fixtures (default).
- `INGESTION_PROVIDER=auto` — selects the request's compliance mode. `official_api_only` requires `YOUTUBE_API_KEY` and never downloads media; `local_research` uses controlled yt-dlp, FFmpeg, and Tesseract processing under the `media_data` volume.
- `LLM_PROVIDER=mock` — deterministic evidence-only answers (default).
- `LLM_PROVIDER=openrouter` — OpenRouter; set `LLM_API_KEY`. If `LLM_MODEL` is empty, the free `openrouter/free` router is used. A specific `:free` model slug also works.
- `LLM_PROVIDER=openai`, `anthropic`, or `gemini` — set `LLM_API_KEY` and `LLM_MODEL`.
- `LLM_PROVIDER=local` or `openai_compatible` — configure `LOCAL_LLM_URL` or `OPENAI_COMPATIBLE_URL` and `LLM_MODEL`.

Postgres remains canonical in every mode. Qdrant is a rebuildable derived index; Redis is transport only. See `docs/TECHNICAL_PRD.md` for the accepted scope.
