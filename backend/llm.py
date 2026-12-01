"""Model clients: Gemini (when a key is set) or an offline mock for demos and tests."""

from __future__ import annotations

import os
from typing import Protocol


class LLMClient(Protocol):
    name: str
    model: str

    def generate(self, system: str, user: str) -> str: ...


class UpstreamError(RuntimeError):
    """The model API failed. ``status`` is 429 when the quota or rate limit was hit."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


class GeminiClient:
    name = "gemini"

    def __init__(self, api_key: str, model: str, temperature: float = 0.3, max_tokens: int = 2048):
        from google import genai
        from google.genai import types

        self._client = genai.Client(api_key=api_key)
        self._types = types
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, system: str, user: str) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system,
            temperature=self.temperature,
            max_output_tokens=self.max_tokens,
        )
        try:
            resp = self._client.models.generate_content(model=self.model, contents=user, config=config)
        except Exception as exc:  # noqa: BLE001 - the SDK raises several error types
            text = str(exc)
            status = 429 if ("429" in text or "RESOURCE_EXHAUSTED" in text) else 502
            raise UpstreamError(text, status) from exc
        return resp.text or ""


class MockClient:
    """Lets the app run with no API key: echoes what would be sent, clearly labelled."""

    name = "mock"
    model = "mock"

    def generate(self, system: str, user: str) -> str:
        question = user.removeprefix("<user_question>").removesuffix("</user_question>").strip()
        return (
            "**Mock mode:** no `GEMINI_API_KEY` is set, so no model was called.\n\n"
            f"Your question was:\n\n```text\n{question}\n```\n\n"
            "Add a key to `.env` and restart the server to get real answers."
        )


def client_from_env() -> LLMClient:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        return MockClient()
    return GeminiClient(
        api_key=key,
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        temperature=float(os.getenv("TEMPERATURE", "0.3")),
    )
