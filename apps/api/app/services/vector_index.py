from dataclasses import dataclass
from uuid import UUID

import httpx

from app.services.embeddings import EmbeddingProvider, ModelRegistry


@dataclass(frozen=True)
class VectorDocument:
    point_id: UUID
    video_id: UUID
    node_type: str
    source_id: UUID
    text: str
    start_time: float | None = None
    end_time: float | None = None
    frame_path: str | None = None
    quality_score: float | None = None


def point_payload(document: VectorDocument) -> dict:
    return {
        "video_id": str(document.video_id),
        "node_type": document.node_type,
        "source_id": str(document.source_id),
        "text": document.text,
        "start_time": document.start_time,
        "end_time": document.end_time,
        "frame_path": document.frame_path,
        "quality_score": document.quality_score,
    }


class QdrantIndex:
    def __init__(self, base_url: str, collection: str, embeddings: EmbeddingProvider) -> None:
        self.base_url = base_url.rstrip("/")
        self.collection = collection
        self.embeddings = embeddings

    async def ensure_collection(self) -> None:
        registry: ModelRegistry = self.embeddings.registry
        vectors = {
            "text_dense": {"size": registry.text_dense, "distance": "Cosine"},
            "image_text": {"size": registry.image_text, "distance": "Cosine"},
            "image_visual": {"size": registry.image_visual, "distance": "Cosine"},
            "visual_dedupe": {"size": registry.visual_dedupe, "distance": "Cosine"},
        }
        async with httpx.AsyncClient(timeout=15) as client:
            existing = await client.get(f"{self.base_url}/collections/{self.collection}")
            if existing.status_code == 200:
                return
            response = await client.put(
                f"{self.base_url}/collections/{self.collection}", json={"vectors": vectors}
            )
            response.raise_for_status()

    async def upsert(self, documents: list[VectorDocument]) -> None:
        if not documents:
            return
        await self.ensure_collection()
        points = []
        for document in documents:
            dense = self.embeddings.embed_text(document.text)
            points.append(
                {
                    "id": str(document.point_id),
                    "vector": {"text_dense": dense, "image_text": dense},
                    "payload": point_payload(document),
                }
            )
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.put(
                f"{self.base_url}/collections/{self.collection}/points?wait=true",
                json={"points": points},
            )
            response.raise_for_status()

    async def search(self, video_id: UUID, query: str, limit: int = 12) -> list[dict]:
        vector = self.embeddings.embed_text(query)
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{self.base_url}/collections/{self.collection}/points/query",
                json={
                    "query": vector,
                    "using": "text_dense",
                    "filter": {
                        "must": [{"key": "video_id", "match": {"value": str(video_id)}}]
                    },
                    "limit": limit,
                    "with_payload": True,
                },
            )
            if response.status_code == 404:
                return []
            response.raise_for_status()
            return response.json().get("result", {}).get("points", [])
