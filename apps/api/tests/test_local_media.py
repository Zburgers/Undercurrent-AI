from app.providers.local_media import hash_similarity, parse_json3_captions


def test_json3_caption_parser_retains_timestamps() -> None:
    cues = parse_json3_captions(
        {"events": [{"tStartMs": 1250, "dDurationMs": 2000, "segs": [{"utf8": "Hello"}]}]}
    )
    assert cues[0].start == 1.25
    assert cues[0].end == 3.25
    assert cues[0].text == "Hello"


def test_hash_similarity() -> None:
    assert hash_similarity(0, 0) == 1
    assert hash_similarity(0, (1 << 64) - 1) == 0
