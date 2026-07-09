# UnderCurrent AI

Local-first, one-video YouTube intelligence dashboard.

## Run

```sh
cp .env.example .env
docker compose up --build
```

Open `http://localhost:13000`, submit a YouTube URL, and follow the job to the dashboard. The initial build uses deterministic mock evidence in the worker, so it is runnable without API keys. See `docs/TECHNICAL_PRD.md` for the architecture and scope.
