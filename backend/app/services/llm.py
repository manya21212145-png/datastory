"""Minimal Google Gemini client (REST). Returns None on any failure so callers
can fall back to rule-based results — the app keeps working without AI (SRS 8.3)."""

import json
import logging

import httpx

from app.config import Settings

log = logging.getLogger("datastory.llm")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiClient:
    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        self.key = settings.gemini_api_key.strip()
        self.model = settings.gemini_model.strip() or "gemini-flash-lite-latest"
        self.client = client or httpx.Client(timeout=httpx.Timeout(25.0, connect=10.0))

    @property
    def enabled(self) -> bool:
        return bool(self.key)

    def generate_json(self, prompt: str) -> dict | None:
        if not self.enabled:
            return None
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        try:
            res = self.client.post(URL.format(model=self.model), json=body, headers={"x-goog-api-key": self.key})
            if res.status_code >= 400:
                log.warning("Gemini returned %s: %s", res.status_code, res.text[:300])
                return None
            parts = res.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(text)
            return data if isinstance(data, dict) else None
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
            log.warning("Gemini call failed: %s", type(exc).__name__)
            return None
