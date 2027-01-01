"""Shared command-line plumbing for scripts/."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from .config import Settings, load_settings, resolve


def parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--submission", type=date.fromisoformat, required=True,
                   help="submission date, YYYY-MM-DD; final puzzles use the three days before it, training the five before those")
    p.add_argument("--out", type=Path, default=Path("outputs"), help="run folder (default: outputs)")
    p.add_argument("--config", type=Path, help="settings file (default: config/settings.yaml)")
    p.add_argument("--news", choices=["guardian", "rss", "fixture"], help="override news.provider")
    p.add_argument("--llm", choices=["gemini", "openai_compatible", "offline"], help="override llm.provider")
    return p


def setup(args) -> tuple[Settings, Path]:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stderr)
    logging.getLogger("httpx").setLevel(logging.WARNING)    # its request log would print the news API key
    return load_settings(args.config, llm={"provider": args.llm}, news={"provider": args.news}), resolve(str(args.out))
