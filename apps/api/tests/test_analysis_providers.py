from app.core.config import get_settings
from app.services.analysis import OpenAICompatibleProvider, get_analysis_provider


def test_openrouter_defaults_to_free_router(monkeypatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    get_settings.cache_clear()
    try:
        provider = get_analysis_provider("openrouter")
        assert isinstance(provider, OpenAICompatibleProvider)
        assert provider.model == "openrouter/free"
        assert provider.base_url == "https://openrouter.ai/api/v1"
    finally:
        get_settings.cache_clear()
