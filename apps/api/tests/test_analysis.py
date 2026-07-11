from uuid import uuid4

from app.services.analysis import MockAnalysisProvider
from app.services.retrieval import RetrievedEvidence


async def test_mock_analysis_cites_only_supplied_evidence() -> None:
    source_id = uuid4()
    evidence = [RetrievedEvidence("ocr_segment", source_id, 42, 42, "Grounded text", 0.8)]
    answer = await MockAnalysisProvider().answer("What matters?", evidence)
    assert "Grounded text" in answer
    assert str(source_id) in answer
    assert "42s" in answer
