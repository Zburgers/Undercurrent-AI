import json
from typing import Protocol

import httpx

from app.core.config import get_settings

from app.services.retrieval import RetrievedEvidence


class AnalysisProvider(Protocol):
    async def answer(self, question: str, evidence: list[RetrievedEvidence]) -> str: ...


class MockAnalysisProvider:
    """Deterministic, evidence-only generator used locally and in tests."""

    async def answer(self, question: str, evidence: list[RetrievedEvidence]) -> str:
        if not evidence:
            return "There is not enough processed evidence to answer this question."
        lines = ["## Evidence-backed answer", ""]
        for item in evidence[:3]:
            when = f"{item.start_time:.0f}s" if item.start_time is not None else "no timestamp"
            lines.append(f"- {item.text} [{item.source_type}:{item.source_id} @ {when}]")
        lines.extend(["", "This answer is limited to the evidence listed above."])
        return "\n".join(lines)


def evidence_prompt(question: str, evidence: list[RetrievedEvidence]) -> str:
    sources = [
        {
            "source_type": item.source_type,
            "source_id": str(item.source_id),
            "start_time": item.start_time,
            "end_time": item.end_time,
            "text": item.text,
            "score": item.score,
        }
        for item in evidence
    ]
    return (
        "Answer using only the supplied evidence JSON. Cite source_id and timestamp inline. "
        "Never invent timestamps, comments, visuals, or claims. State uncertainty when the "
        "evidence is insufficient.\n\nQuestion: "
        + question
        + "\n\nEvidence:\n"
        + json.dumps(sources, ensure_ascii=False)
    )


class OpenAICompatibleProvider:
    def __init__(
        self, base_url: str, api_key: str, model: str, extra_headers: dict[str, str] | None = None
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.extra_headers = extra_headers or {}

    async def answer(self, question: str, evidence: list[RetrievedEvidence]) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", **self.extra_headers},
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": evidence_prompt(question, evidence)}],
                    "temperature": 0,
                },
            )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


class AnthropicProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key, self.model = api_key, model

    async def answer(self, question: str, evidence: list[RetrievedEvidence]) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": 2048,
                    "temperature": 0,
                    "messages": [
                        {"role": "user", "content": evidence_prompt(question, evidence)}
                    ],
                },
            )
        response.raise_for_status()
        return "\n".join(block["text"] for block in response.json()["content"] if block["type"] == "text")


class GeminiProvider:
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key, self.model = api_key, model

    async def answer(self, question: str, evidence: list[RetrievedEvidence]) -> str:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self.api_key},
                json={
                    "contents": [
                        {"role": "user", "parts": [{"text": evidence_prompt(question, evidence)}]}
                    ],
                    "generationConfig": {"temperature": 0},
                },
            )
        response.raise_for_status()
        return "\n".join(
            part["text"] for part in response.json()["candidates"][0]["content"]["parts"]
        )


def get_analysis_provider(name: str) -> AnalysisProvider:
    if name == "mock":
        return MockAnalysisProvider()
    settings = get_settings()
    if name == "local":
        if not settings.llm_model:
            raise RuntimeError("LLM_MODEL is required for the local provider")
        return OpenAICompatibleProvider(
            settings.local_llm_url, settings.llm_api_key or "local", settings.llm_model
        )
    if name == "openrouter":
        if not settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY is required for the OpenRouter provider")
        return OpenAICompatibleProvider(
            "https://openrouter.ai/api/v1",
            settings.llm_api_key,
            settings.llm_model or "openrouter/free",
            {
                "HTTP-Referer": settings.llm_app_url,
                "X-OpenRouter-Title": settings.llm_app_title,
            },
        )
    if name == "openai_compatible":
        if not settings.openai_compatible_url or not settings.llm_model:
            raise RuntimeError(
                "OPENAI_COMPATIBLE_URL and LLM_MODEL are required for openai_compatible"
            )
        return OpenAICompatibleProvider(
            settings.openai_compatible_url,
            settings.llm_api_key or "local",
            settings.llm_model,
        )
    if not settings.llm_api_key or not settings.llm_model:
        raise RuntimeError(f"LLM_API_KEY and LLM_MODEL are required for provider {name!r}")
    if name == "openai":
        return OpenAICompatibleProvider("https://api.openai.com/v1", settings.llm_api_key, settings.llm_model)
    if name == "anthropic":
        return AnthropicProvider(settings.llm_api_key, settings.llm_model)
    if name == "gemini":
        return GeminiProvider(settings.llm_api_key, settings.llm_model)
    raise RuntimeError(
        f"Analysis provider {name!r} is not configured. Use 'mock' or install a provider adapter."
    )
