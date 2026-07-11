import re
from dataclasses import dataclass
from datetime import timedelta

import httpx

from app.services.youtube import extract_youtube_video_id

TIMESTAMP_RE = re.compile(r"(?<!\d)(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?!\d)")


@dataclass(frozen=True)
class VideoMetadata:
    title: str
    channel_name: str | None
    channel_id: str | None
    description: str | None
    duration_seconds: float | None
    thumbnail_url: str | None


@dataclass(frozen=True)
class ProviderComment:
    external_id: str
    author_name: str | None
    text: str
    like_count: int


def parse_iso8601_duration(value: str) -> float:
    match = re.fullmatch(
        r"P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?"
        r"(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?",
        value,
    )
    if not match:
        raise ValueError(f"Invalid ISO-8601 duration: {value}")
    parts = {name: float(number or 0) for name, number in match.groupdict().items()}
    return timedelta(**parts).total_seconds()


def explicit_timestamp(text: str) -> float | None:
    match = TIMESTAMP_RE.search(text)
    if not match:
        return None
    hours, minutes, seconds = match.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)


class YouTubeDataProvider:
    """Official YouTube Data API adapter; it never downloads media."""

    api_url = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str, timeout: float = 20) -> None:
        if not api_key:
            raise ValueError("YOUTUBE_API_KEY is required for the official YouTube provider")
        self.api_key = api_key
        self.timeout = timeout

    async def metadata(self, url: str) -> VideoMetadata:
        video_id = extract_youtube_video_id(url)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{self.api_url}/videos",
                params={
                    "part": "snippet,contentDetails",
                    "id": video_id,
                    "key": self.api_key,
                },
            )
        response.raise_for_status()
        items = response.json().get("items", [])
        if not items:
            raise LookupError("YouTube video was not found or is not API-accessible")
        snippet = items[0]["snippet"]
        details = items[0]["contentDetails"]
        thumbnails = snippet.get("thumbnails", {})
        thumbnail = thumbnails.get("maxres") or thumbnails.get("high") or {}
        return VideoMetadata(
            title=snippet["title"],
            channel_name=snippet.get("channelTitle"),
            channel_id=snippet.get("channelId"),
            description=snippet.get("description"),
            duration_seconds=parse_iso8601_duration(details["duration"]),
            thumbnail_url=thumbnail.get("url"),
        )

    async def comments(self, url: str, limit: int = 200) -> list[ProviderComment]:
        video_id = extract_youtube_video_id(url)
        comments: list[ProviderComment] = []
        page_token: str | None = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            while len(comments) < limit:
                params = {
                    "part": "snippet",
                    "videoId": video_id,
                    "maxResults": min(100, limit - len(comments)),
                    "textFormat": "plainText",
                    "order": "relevance",
                    "key": self.api_key,
                }
                if page_token:
                    params["pageToken"] = page_token
                response = await client.get(f"{self.api_url}/commentThreads", params=params)
                response.raise_for_status()
                payload = response.json()
                for item in payload.get("items", []):
                    snippet = item["snippet"]["topLevelComment"]["snippet"]
                    comments.append(
                        ProviderComment(
                            external_id=item["snippet"]["topLevelComment"]["id"],
                            author_name=snippet.get("authorDisplayName"),
                            text=snippet["textDisplay"],
                            like_count=int(snippet.get("likeCount", 0)),
                        )
                    )
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
        return comments
