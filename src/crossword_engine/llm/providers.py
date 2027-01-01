from __future__ import annotations

import os
from pathlib import Path

import httpx

from ..config import LLMConfig, resolve
from .base import LLMClient, LLMError, TransientLLMError


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    try:
        r = httpx.post(url, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        raise TransientLLMError(type(exc).__name__) from exc
    if r.status_code == 429 or r.status_code >= 500:
        after = r.headers.get("retry-after", "")
        raise TransientLLMError(f"HTTP {r.status_code}", float(after) if after.isdigit() else None)
    if r.status_code >= 400:
        raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


class GeminiClient(LLMClient):
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"

    def _raw(self, system, user, schema):
        key = os.environ.get("GEMINI_API_KEY", "")
        if not key:
            raise LLMError("GEMINI_API_KEY is not set. Copy .env.example to .env and add it, "
                           "or run with --llm offline.")
        cfg: dict = {"responseMimeType": "application/json", "responseSchema": schema}
        if self.temperature is not None:
            cfg["temperature"] = self.temperature
        if self.thinking:
            cfg["thinkingConfig"] = {"thinkingLevel": self.thinking}
        data = _post(self.URL.format(self.model), {"x-goog-api-key": key}, {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": cfg}, self.timeout)
        try:
            parts = data["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError) as exc:
            raise TransientLLMError(f"empty response: {str(data)[:200]}") from exc
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        u = data.get("usageMetadata", {})
        return text, {"input_tokens": u.get("promptTokenCount"),
                      "output_tokens": (u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0)}




class OpenAICompatibleClient(LLMClient):
    """Any /chat/completions server: Ollama, llama.cpp, Groq, OpenRouter, OpenAI ..."""

    def __init__(self, *args, base_url: str, **kwargs):
        super().__init__(*args, **kwargs)
        self.base_url = base_url.rstrip("/")

    def _raw(self, system, user, schema):
        key = os.environ.get("OPENAI_COMPATIBLE_API_KEY") or "none"
        body = {"model": self.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "reply", "schema": schema}}}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        data = _post(f"{self.base_url}/chat/completions", {"Authorization": f"Bearer {key}"}, body, self.timeout)
        u = data.get("usage") or {}
        return data["choices"][0]["message"]["content"] or "", {
            "input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens")}


def make_client(cfg: LLMConfig, role: str) -> LLMClient:
    """role is "creator" or "player"; each has its own model, thinking level and cache folder."""
    model = cfg.creator_model if role == "creator" else cfg.player_model
    thinking = cfg.creator_thinking if role == "creator" else cfg.player_thinking
    common = dict(thinking=thinking, temperature=cfg.temperature, timeout=cfg.timeout_seconds,
                  max_retries=cfg.max_retries, cache_dir=Path(resolve(cfg.cache_dir)) / role)
    if cfg.provider == "gemini":
        return GeminiClient(model, requests_per_minute=cfg.requests_per_minute, **common)
    if cfg.provider == "openai_compatible":
        return OpenAICompatibleClient(model, base_url=cfg.base_url,
                                      requests_per_minute=cfg.requests_per_minute, **common)
    from .offline import OfflineClient
    return OfflineClient("offline-heuristic")
