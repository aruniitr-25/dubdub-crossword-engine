"""Provider-independent structured LLM calls: cache, throttle, retry, validation, usage."""
from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
INPUT_MARKER = "\n\nINPUT_JSON:\n"


class LLMError(RuntimeError):
    """The model could not produce a usable answer."""


class TransientLLMError(LLMError):
    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


def inline_schema(model: type[BaseModel]) -> dict:
    """JSON schema without $ref or decorative keys, the subset every provider accepts."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def walk(node, is_properties=False):
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].split("/")[-1]])
            return {k: walk(v, k == "properties") for k, v in node.items()
                    if is_properties or k not in {"title", "additionalProperties", "default"}}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


class LLMClient(ABC):
    def __init__(self, model: str, *, thinking: str | None = None, temperature: float | None = None,
                 timeout: float = 180, max_output_tokens: int = 16000, max_retries: int = 5, requests_per_minute: float = 0,
                 cache_dir: Path | None = None, sleep=time.sleep):
        self.model, self.thinking, self.temperature = model, thinking, temperature
        self.timeout, self.max_retries = timeout, max_retries
        self.max_output_tokens = max_output_tokens
        self.interval = 60 / requests_per_minute if requests_per_minute else 0
        self.cache_dir = cache_dir
        self._sleep, self._last = sleep, 0.0
        self.usage = {"calls": 0, "cache_hits": 0, "input_tokens": 0, "output_tokens": 0}

    @abstractmethod
    def _raw(self, system: str, user: str, schema: dict) -> tuple[str, dict]:
        """Return (text, {"input_tokens", "output_tokens"}). Raise TransientLLMError to retry."""

    def complete(self, system: str, payload: dict, schema: type[T]) -> T:
        user = system_suffix(schema) + INPUT_MARKER + json.dumps(payload, ensure_ascii=False, sort_keys=True)
        js = inline_schema(schema)
        key = hashlib.sha256(json.dumps(
            [type(self).__name__, self.model, self.thinking, self.temperature, system, user, js],
            sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if path and path.exists():
            self.usage["cache_hits"] += 1
            return schema.model_validate_json(path.read_text())
        error: Exception | None = None
        for attempt in range(self.max_retries):
            self._throttle()
            try:
                text, usage = self._raw(system, user, js)
                self.usage["calls"] += 1
                for k, v in usage.items():
                    self.usage[k] += v or 0
                result = schema.model_validate_json(strip_fences(text))
            except TransientLLMError as exc:
                error = exc
                delay = exc.retry_after or min(60, 2 ** attempt * 2) + random.random()
                log.warning("transient LLM failure (%s), retrying in %.0fs", exc, delay)
                self._sleep(delay)
                continue
            except ValidationError as exc:
                error = exc
                log.warning("malformed model response (%d errors), asking again", exc.error_count())
                continue
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(result.model_dump_json())
                tmp.replace(path)
            return result
        raise LLMError(f"{self.model}: no usable response after {self.max_retries} attempts: {error}")

    def _throttle(self) -> None:
        wait = self._last + self.interval - time.monotonic()
        if self._last and wait > 0:
            self._sleep(wait)
        self._last = time.monotonic()


def system_suffix(schema: type[BaseModel]) -> str:
    return f"Reply with JSON only, matching the {schema.__name__} schema."


def strip_fences(text: str) -> str:
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start >= 0 and end > start else text
