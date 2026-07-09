import asyncio
from uuid import UUID

from faststream import FastStream

from app.worker.broker import broker
from app.worker.mock_pipeline import run_mock_pipeline


@broker.subscriber("video.submitted")
async def process_submitted_video(job_id: str) -> None:
    await run_mock_pipeline(UUID(job_id))


if __name__ == "__main__":
    asyncio.run(FastStream(broker).run())
