import math

from app.services.embeddings import MockEmbeddingProvider


def test_mock_embeddings_are_deterministic_and_normalized() -> None:
    provider = MockEmbeddingProvider(16)
    first = provider.embed_text("timestamped evidence")
    assert first == provider.embed_text("timestamped evidence")
    assert len(first) == 16
    assert math.isclose(sum(value * value for value in first), 1.0)
