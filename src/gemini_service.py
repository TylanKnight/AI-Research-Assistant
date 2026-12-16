import os

import httpx
from google import genai
from google.genai import types


class GeminiService:
    """One request per model, with fallback on temporary service errors."""

    MODELS = ("gemini-3.5-flash", "gemini-3.5-flash-lite")

    def __init__(self, *, timeout_ms=30000):
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("AI service is not configured.")
        self.client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)
            ),
        )

    def generate(self, prompt: str) -> str:
        for model in self.MODELS:
            try:
                response = self.client.models.generate_content(model=model, contents=prompt)
                if response.text and response.text.strip():
                    return response.text
            except (TimeoutError, httpx.TimeoutException) as exc:
                raise RuntimeError("AI request timed out. Please try again.") from exc
            except Exception as exc:
                if getattr(exc, "code", None) not in (429, 503):
                    raise RuntimeError("AI request failed. Please try again later.") from exc
        raise RuntimeError("AI service is busy or returned no text. Please try again later.")

