import pytest
from fastapi import HTTPException

from app.services.youtube import extract_youtube_video_id


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://m.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_extract_youtube_video_id(url: str, expected: str) -> None:
    assert extract_youtube_video_id(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "https://localhost/watch?v=dQw4w9WgXcQ",
        "https://example.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_rejects_non_youtube_urls(url: str) -> None:
    with pytest.raises(HTTPException):
        extract_youtube_video_id(url)
