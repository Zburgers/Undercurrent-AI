from app.services.retrieval import fusion_score


def test_fusion_prefers_matching_weighted_evidence() -> None:
    matching = fusion_score("postgres retries", "Postgres makes retries safe", "transcript_segment")
    unrelated = fusion_score("postgres retries", "A visual title card", "transcript_segment")
    assert matching > unrelated


def test_fusion_applies_quality_and_temporal_boost() -> None:
    base = fusion_score("evidence", "evidence", "comment", quality=0.1)
    boosted = fusion_score(
        "evidence", "evidence", "comment", quality=0.9, timestamp=100, focus_timestamp=110
    )
    assert boosted > base
