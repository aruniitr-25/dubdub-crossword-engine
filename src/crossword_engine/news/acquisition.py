"""Builds the daily edition: the fixed set of articles both agents work from.

The edition is chosen before and without the creator, so which articles are in it, and their
order, says nothing about the answers.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone

from ..config import NewsConfig, resolve
from ..schemas import TOPICS, Article, tokens
from .providers import NewsError, NewsProvider, make_provider

log = logging.getLogger(__name__)


def similar(a: str, b: str) -> bool:
    x, y = set(tokens(a)), set(tokens(b))
    return bool(x and y) and len(x & y) / len(x | y) >= 0.7


class NewsDesk:
    def __init__(self, cfg: NewsConfig, provider: NewsProvider | None = None):
        self.cfg, self.provider = cfg, provider or make_provider(cfg)

    def edition(self, day: date, used_urls: set[str] = frozenset()) -> list[Article]:
        """Articles published on `day` only. Raises NewsError rather than filling in from other days."""
        raw = self._fetch(day)
        kept: list[Article] = []
        dropped = {"wrong_date": 0, "too_short": 0, "already_used": 0, "duplicate": 0}
        for a in raw:
            if a.published_date != day:
                dropped["wrong_date"] += 1
            elif len(a.text) < self.cfg.min_chars:
                dropped["too_short"] += 1
            elif a.url in used_urls:
                dropped["already_used"] += 1
            elif any(a.url == k.url or similar(a.title, k.title) for k in kept):
                dropped["duplicate"] += 1
            else:
                kept.append(a.model_copy(update={"text": truncate(a.text, self.cfg.max_chars)}))
        edition = []
        for topic in TOPICS:
            limit = self.cfg.other if topic == "other" else self.cfg.per_category
            picked = spread([a for a in kept if a.category == topic], limit)
            if topic != "other" and len(picked) < 3:
                raise NewsError(f"only {len(picked)} usable {topic} articles were published on {day} "
                                f"({self.provider.name}); refusing to use another day's news")
            edition += picked
        log.info("edition %s: %d articles, dropped %s", day, len(edition), dropped)
        return sorted(edition, key=lambda a: a.id)

    def _fetch(self, day: date) -> list[Article]:
        if self.provider.name == "fixture":
            return self.provider.fetch(day)
        path = resolve(self.cfg.cache_dir) / f"{self.provider.name}-{day}.json"
        if path.exists():
            return [Article.model_validate(a) for a in json.loads(path.read_text())]
        if day >= datetime.now(timezone.utc).date():
            raise NewsError(f"{day} is not over yet (UTC), so its news is incomplete")
        articles = self.provider.fetch(day)
        if articles:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps([a.model_dump(mode="json") for a in articles], ensure_ascii=False, indent=1))
        return articles


def spread(articles: list[Article], limit: int) -> list[Article]:
    """Round-robin over sections (cricket is not crowded out by football), id order inside each."""
    groups: dict[str, list[Article]] = {}
    for a in sorted(articles, key=lambda a: a.id):
        groups.setdefault(a.section, []).append(a)
    out: list[Article] = []
    while len(out) < limit and any(groups.values()):
        for key in sorted(groups):
            if groups[key] and len(out) < limit:
                out.append(groups[key].pop(0))
    return out


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[:end + 1] if end > limit // 2 else cut
