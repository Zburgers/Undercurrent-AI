from uuid import uuid4

from app.services.vector_index import VectorDocument, point_payload


def test_qdrant_payload_retains_source_and_timing() -> None:
    video_id, source_id = uuid4(), uuid4()
    payload = point_payload(
        VectorDocument(source_id, video_id, "ocr_segment", source_id, "Visible text", 42, 42)
    )
    assert payload["video_id"] == str(video_id)
    assert payload["source_id"] == str(source_id)
    assert payload["start_time"] == 42
    assert payload["node_type"] == "ocr_segment"
