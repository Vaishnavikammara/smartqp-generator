"""
Single wrapper for every LLM call in SmartQP.

SMARTQP_LLM_MODE:
  mock  deterministic and offline. No network call is ever made; callers receive
        None and use their deterministic logic. Used by all tests.
  live  Gemini through the existing GeminiClient. Any failure or malformed reply
        returns None, the reason is logged, and the caller falls back to
        deterministic logic. The app never crashes on a bad LLM reply.
If the variable is unset, the mode is live when a Gemini key is configured and
mock otherwise.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional, List

logger = logging.getLogger("smartqp.llm")


def llm_mode() -> str:
    mode = (os.getenv("SMARTQP_LLM_MODE") or "").strip().lower()
    if mode in ("mock", "live"):
        return mode
    return "live" if (os.getenv("GEMINI_API_KEY") or "").strip() else "mock"


def is_mock() -> bool:
    """True only when mock mode is requested explicitly. With the variable unset,
    calls are attempted live and fall back when no key is configured."""
    return (os.getenv("SMARTQP_LLM_MODE") or "").strip().lower() == "mock"


def parse_json_reply(text: str) -> Optional[Any]:
    """Robustly extracts the first JSON object or array from an LLM reply."""
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I | re.M).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    for opener, closer in (("[", "]"), ("{", "}")):
        start = t.find(opener)
        end = t.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(t[start:end + 1])
            except Exception:
                continue
    return None


class LLM:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.last_error: Optional[str] = None

    @property
    def mode(self) -> str:
        return llm_mode()

    def available(self) -> bool:
        if is_mock():
            return False
        from app.services.gemini_client import GeminiClient
        return GeminiClient(api_key=self.api_key).is_configured()

    def complete_json(self, system_prompt: str, user_prompt: str, purpose: str = "") -> Optional[Any]:
        if is_mock():
            self.last_error = "mock mode"
            return None
        try:
            from app.services.gemini_client import GeminiClient
            client = GeminiClient(api_key=self.api_key)
            if not client.is_configured():
                self.last_error = "no Gemini API key configured"
                logger.info("LLM[%s] skipped: %s", purpose, self.last_error)
                return None
            raw = client.generate_raw_content(system_prompt, user_prompt)
            data = parse_json_reply(raw)
            if data is None:
                self.last_error = "malformed JSON reply"
                logger.warning("LLM[%s] fallback to deterministic logic: %s", purpose, self.last_error)
            return data
        except Exception as e:  # network, quota, SDK errors
            self.last_error = f"{type(e).__name__}: {e}"
            logger.warning("LLM[%s] fallback to deterministic logic: %s", purpose, self.last_error)
            return None

    def classify_heading(self, heading: str, sections: List[str]) -> Optional[str]:
        """Only used for headings the rule-based classifier cannot place."""
        if is_mock():
            return None
        data = self.complete_json(
            "You label headings of university course plan documents. Reply with JSON only.",
            f'Heading: "{heading}"\nAllowed labels: {", ".join(sections)}\n'
            'Return {"label": "<one allowed label or other>"}. Learning objectives are not course outcomes.',
            purpose="classify_heading",
        )
        if isinstance(data, dict) and data.get("label") in sections:
            return data["label"]
        return None
