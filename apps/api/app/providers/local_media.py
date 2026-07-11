import asyncio
import json
from pathlib import Path

from PIL import Image

from app.services.processing import CaptionCue


async def run_command(*args: str, timeout: int = 1800) -> str:
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise RuntimeError(f"Command timed out: {args[0]}")
    if process.returncode:
        message = stderr.decode(errors="replace")[-2000:]
        raise RuntimeError(f"{args[0]} failed: {message}")
    return stdout.decode(errors="replace")


def parse_json3_captions(payload: dict) -> list[CaptionCue]:
    cues = []
    for event in payload.get("events", []):
        text = "".join(segment.get("utf8", "") for segment in event.get("segs", [])).strip()
        if not text or text == "\n":
            continue
        start = float(event.get("tStartMs", 0)) / 1000
        duration = float(event.get("dDurationMs", 0)) / 1000
        cues.append(CaptionCue(start, start + max(duration, 0.1), text.replace("\n", " ")))
    return cues


def average_hash(path: Path, size: int = 8) -> int:
    with Image.open(path) as image:
        pixels = list(image.convert("L").resize((size, size)).getdata())
    average = sum(pixels) / len(pixels)
    return sum((1 << index) for index, value in enumerate(pixels) if value >= average)


def hash_similarity(left: int, right: int, bits: int = 64) -> float:
    return 1 - (left ^ right).bit_count() / bits


async def yt_dlp_metadata(url: str) -> dict:
    return json.loads(await run_command("yt-dlp", "--dump-single-json", "--skip-download", url))
