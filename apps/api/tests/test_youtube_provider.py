import pytest

from app.providers.youtube import explicit_timestamp, parse_iso8601_duration


@pytest.mark.parametrize(
    "value,expected", [("PT10M12S", 612), ("PT1H2M3S", 3723), ("P1DT2S", 86402)]
)
def test_parse_youtube_duration(value: str, expected: float) -> None:
    assert parse_iso8601_duration(value) == expected


@pytest.mark.parametrize(
    "text,expected", [("See 5:20", 320), ("At 1:02:03 it changes", 3723), ("none", None)]
)
def test_explicit_comment_timestamp(text: str, expected: float | None) -> None:
    assert explicit_timestamp(text) == expected
