import asyncio
import logging
import sys
import time
from typing import Any
import httpx

from app.core.config import Settings, get_settings
from app.integrations import offline_ai

logger = logging.getLogger(__name__)


class GeminiAPIError(Exception):
    """Raised when the Gemini API returns an error or fails retries."""
    pass


class GeminiClient:
    """Resilient client for interacting with the Google Gemini API with JSON mode and an offline fallback."""

    _last_failure: float | None = None

    def __init__(self, settings: Settings | None = None, is_mock: bool | None = None) -> None:
        self.settings = settings or get_settings()
        self.is_mock = is_mock if is_mock is not None else (
            getattr(self.settings, "app_env", "") == "test"
            or "pytest" in sys.modules
            or not self.settings.gemini_configured
        )
        self.api_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.settings.gemini_model}:generateContent"

    async def generate_json(
        self,
        prompt: str,
        system_instruction: str | None = None,
        max_retries: int = 2,
        initial_backoff: float = 1.0,
    ) -> str:
        """Ask Gemini for structured JSON. If it is unavailable or out of quota, use the built-in rules."""
        if self.is_mock:
            return offline_ai.generate(prompt)
        try:
            text = await self._request_json(prompt, system_instruction, max_retries, initial_backoff)
        except GeminiAPIError as exc:
            logger.warning("Gemini is unavailable, using built-in rules: %s", exc)
            GeminiClient._last_failure = time.monotonic()
            return offline_ai.generate(prompt)
        GeminiClient._last_failure = None
        return text

    @classmethod
    def recently_failed(cls) -> bool:
        return cls._last_failure is not None and time.monotonic() - cls._last_failure < 600

    async def _request_json(
        self,
        prompt: str,
        system_instruction: str | None,
        max_retries: int,
        initial_backoff: float,
    ) -> str:
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key,
        }

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": 0.2,
            },
        }

        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        backoff = initial_backoff
        for attempt in range(1, max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.settings.gemini_timeout_seconds) as client:
                    response = await client.post(
                        self.api_url,
                        headers=headers,
                        json=payload,
                    )

                if response.status_code == 200:
                    data = response.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        raise GeminiAPIError("No candidates returned from Gemini API")
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if not parts:
                        raise GeminiAPIError("Empty content parts in Gemini response")
                    return parts[0].get("text", "{}")

                # Handle rate limiting or server errors with backoff
                if response.status_code == 429:
                    raise GeminiAPIError("Gemini API quota exceeded")

                if response.status_code in (500, 502, 503, 504):
                    logger.warning(
                        "Gemini API returned status %d (attempt %d/%d). Retrying in %.2fs...",
                        response.status_code,
                        attempt,
                        max_retries,
                        backoff,
                    )
                    if attempt == max_retries:
                        raise GeminiAPIError("Gemini API unavailable after retries")
                    await asyncio.sleep(backoff)
                    backoff *= 2
                else:
                    raise GeminiAPIError(
                        f"Gemini API client error {response.status_code}: {response.text}"
                    )

            except httpx.RequestError as exc:
                logger.warning(
                    "HTTP connection error contacting Gemini API (attempt %d/%d): %s",
                    attempt,
                    max_retries,
                    exc,
                )
                if attempt == max_retries:
                    raise GeminiAPIError("Gemini API connection failed after retries")
                await asyncio.sleep(backoff)
                backoff *= 2

        raise GeminiAPIError("Maximum retries exceeded without response")

    async def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        max_retries: int = 3,
        initial_backoff: float = 1.0,
    ) -> str:
        """Send a prompt to Gemini requesting freeform plain text, with retry and backoff."""
        if self.is_mock:
            return "Keep up the great momentum and solve one Medium problem each day!"

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key,
        }

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.3,
            },
        }

        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        backoff = initial_backoff
        for attempt in range(1, max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.settings.gemini_timeout_seconds) as client:
                    response = await client.post(
                        self.api_url,
                        headers=headers,
                        json=payload,
                    )

                if response.status_code == 200:
                    data = response.json()
                    candidates = data.get("candidates", [])
                    if not candidates:
                        return ""
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if not parts:
                        return ""
                    return parts[0].get("text", "").strip()

                if response.status_code == 429:
                    logger.warning("Gemini API quota exceeded (HTTP 429); returning default recommendation text.")
                    return "Focus on practicing medium difficulty problems to strengthen your algorithm fundamentals."

                if response.status_code in (500, 502, 503, 504):
                    if attempt == max_retries:
                        return "Focus on practicing medium difficulty problems to strengthen your algorithm fundamentals."
                    await asyncio.sleep(backoff)
                    backoff *= 2
                else:
                    return ""

            except Exception:
                if attempt == max_retries:
                    return ""
                await asyncio.sleep(backoff)
                backoff *= 2

        return ""
