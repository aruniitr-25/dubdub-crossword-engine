from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[2]


class _Cfg(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LLMConfig(_Cfg):
    provider: Literal["gemini", "openai_compatible", "offline"]
    creator_model: str
    player_model: str
    creator_thinking: str | None = None
    player_thinking: str | None = None
    creator_temperature: float | None = None
    player_temperature: float | None = None
    base_url: str = ""
    json_mode: Literal["json_schema", "json_object"] = "json_schema"
    requests_per_minute: float = 8
    timeout_seconds: float = 180
    max_output_tokens: int = 16000
    max_retries: int = 5
    cache_dir: str = ".cache/llm"


class NewsConfig(_Cfg):
    provider: Literal["guardian", "rss", "fixture"]
    per_category: int = 8
    other: int = 6
    max_chars: int = 2500
    min_chars: int = 500
    cache_dir: str = "data/raw"
    rss_feeds: dict[str, list[str]] = {}


class CreatorConfig(_Cfg):
    articles_per_call: int = 6
    candidates_per_article: int = 4
    layouts: int = 1200
    refine_steps: int = 400
    max_words_per_article: int = 1
    review_attempts: int = 8


class PlayerConfig(_Cfg):
    guesses_per_turn: int = 3
    votes: int = 1


class Settings(_Cfg):
    seed: int
    llm: LLMConfig
    news: NewsConfig
    creator: CreatorConfig
    player: PlayerConfig


def load_settings(path: str | Path | None = None, **overrides: dict) -> Settings:
    """Load YAML settings; overrides is {section: {key: value}} from the command line."""
    load_dotenv(ROOT / ".env")
    raw = yaml.safe_load(Path(path or ROOT / "config/settings.yaml").read_text())
    for section, values in overrides.items():
        raw[section].update({k: v for k, v in values.items() if v is not None})
    return Settings.model_validate(raw)


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p
