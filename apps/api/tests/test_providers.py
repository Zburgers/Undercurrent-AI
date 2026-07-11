import pytest

from app.services.analysis import MockAnalysisProvider, get_analysis_provider
from app.worker.pipeline import MockStageProvider, get_stage_provider


def test_default_provider_registries_are_explicit() -> None:
    assert isinstance(get_stage_provider("mock"), MockStageProvider)
    assert isinstance(get_analysis_provider("mock"), MockAnalysisProvider)


def test_unconfigured_external_providers_fail_closed() -> None:
    with pytest.raises(RuntimeError, match="not available"):
        get_stage_provider("youtube_unknown")
    with pytest.raises(RuntimeError, match="required"):
        get_analysis_provider("openai")
