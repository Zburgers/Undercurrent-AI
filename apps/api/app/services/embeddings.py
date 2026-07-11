import hashlib
import math
import re
from dataclasses import dataclass
from typing import Protocol

TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class ModelRegistry:
    text_dense: int
    image_text: int
    image_visual: int
    visual_dedupe: int


class EmbeddingProvider(Protocol):
    @property
    def registry(self) -> ModelRegistry: ...

    def embed_text(self, text: str) -> list[float]: ...


class MockEmbeddingProvider:
    """Deterministic local vectors for tests and keyless development."""

    def __init__(self, dimension: int = 64) -> None:
        if dimension < 8:
            raise ValueError("Embedding dimension must be at least 8")
        self._registry = ModelRegistry(dimension, dimension, dimension, dimension)

    @property
    def registry(self) -> ModelRegistry:
        return self._registry

    def embed_text(self, text: str) -> list[float]:
        vector = [0.0] * self.registry.text_dense
        for token in TOKEN_RE.findall(text.lower()):
            digest = hashlib.sha256(token.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % len(vector)
            vector[index] += -1.0 if digest[4] & 1 else 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


def get_embedding_provider(name: str, dimension: int = 64) -> EmbeddingProvider:
    if name == "mock":
        return MockEmbeddingProvider(dimension)
    raise RuntimeError(f"Embedding provider {name!r} is not configured")
