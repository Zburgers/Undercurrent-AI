from app.services.processing import (
    CaptionCue,
    classify_comment,
    comment_quality,
    segment_captions,
)


def test_caption_segmentation_keeps_timing_and_overlap() -> None:
    cues = [CaptionCue(index * 10, index * 10 + 9, f"Sentence {index}.") for index in range(14)]
    segments = segment_captions(cues, target_seconds=60, overlap_seconds=12)
    assert 50 <= segments[0].end - segments[0].start <= 90
    assert segments[1].start < segments[0].end
    assert segments[-1].end == cues[-1].end


def test_comment_intent_and_quality() -> None:
    assert classify_comment("5:20 How can this recover from an error?") == "question"
    assert classify_comment("Message me on Telegram for a crypto giveaway") == "spam"
    assert comment_quality("5:20 Detailed and useful question about retries", 50) > comment_quality(
        "Telegram crypto giveaway", 0
    )
