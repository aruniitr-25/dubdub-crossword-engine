"""News sources behind one interface: fetch(day) -> list[Article], strictly for that day."""
from __future__ import annotations

import hashlib
import html
import logging
import os
import re
import time
from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from html.parser import HTMLParser

import feedparser
import httpx

from ..config import NewsConfig
from ..schemas import Article

log = logging.getLogger(__name__)
USER_AGENT = "crossword-engine/1.0 (educational project)"


class NewsError(RuntimeError):
    """News for the requested day could not be fetched."""


def article_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:10]


def http_get(url: str, *, params: dict | None = None, headers: dict | None = None, retries: int = 4, sleep=time.sleep) -> httpx.Response:
    last = ""
    for attempt in range(retries):
        try:
            r = httpx.get(url, params=params, timeout=30, follow_redirects=True,
                          headers={"User-Agent": USER_AGENT, **(headers or {})})
            if r.status_code < 400:
                return r
            last = f"HTTP {r.status_code}"
            if r.status_code != 429 and r.status_code < 500:
                break
        except httpx.HTTPError as exc:
            last = type(exc).__name__
        if attempt < retries - 1:
            sleep(2 ** attempt * 2)
    raise NewsError(f"GET {url} failed: {last}")


class NewsProvider(ABC):
    name: str

    @abstractmethod
    def fetch(self, day: date) -> list[Article]:
        ...


class GuardianProvider(NewsProvider):
    """Guardian Open Platform: dated archive with sections and full text, free developer key."""
    name = "guardian"
    URL = "https://content.guardianapis.com/search"
    SECTIONS = {
        "sports": ["sport", "football"],
        "entertainment": ["film", "music", "tv-and-radio", "stage", "culture"],
        "current_affairs": ["politics", "business", "technology"],
        "other": ["world", "uk-news", "us-news", "australia-news", "science", "environment", "society"],
    }
    # Formats that are not one news story.
    SKIP_TAGS = {"tone/minutebyminute", "tone/letters", "tone/quizzes", "tone/recipes", "tone/comment",
                 "tone/editorials", "tone/livebloglist"}

    def fetch(self, day):
        key = os.environ.get("GUARDIAN_API_KEY", "")
        if not key:
            raise NewsError("GUARDIAN_API_KEY is not set. Register a free developer key at "
                            "https://open-platform.theguardian.com/access/ and add it to .env.")
        out = []
        for category, sections in self.SECTIONS.items():
            r = http_get(self.URL, params={
                "section": "|".join(sections), "from-date": day.isoformat(), "to-date": day.isoformat(),
                "use-date": "published", "order-by": "newest", "page-size": 50, "show-tags": "tone",
                "type": "article", "show-fields": "bodyText,firstPublicationDate"},
                headers={"api-key": key})       # a header keeps the key out of URLs and logs
            for item in r.json()["response"]["results"]:
                if {t["id"] for t in item.get("tags", [])} & self.SKIP_TAGS:
                    continue
                # An updated article gets a new publication date; its first one shows it is older news.
                first = item.get("fields", {}).get("firstPublicationDate", item["webPublicationDate"])[:10]
                if first != day.isoformat():
                    log.info("skipped, first published on %s: %s", first, item["webUrl"])
                    continue
                out.append(Article(
                    id=article_id(item["webUrl"]), title=clean(item["webTitle"]), url=item["webUrl"],
                    published_date=date.fromisoformat(item["webPublicationDate"][:10]),
                    category=category, section=item["sectionId"],
                    text=clean(item.get("fields", {}).get("bodyText", ""))))
        return out


class RSSProvider(NewsProvider):
    """Live feeds. Feeds only hold the last day or two, so older days raise NewsError upstream."""
    name = "rss"

    def __init__(self, feeds: dict[str, list[str]]):
        self.feeds = feeds

    def fetch(self, day):
        out, failures = [], []
        for category, urls in self.feeds.items():
            for feed in urls:
                try:
                    entries = feedparser.parse(http_get(feed).content).entries
                except NewsError as exc:
                    failures.append(str(exc))
                    log.warning("feed skipped: %s", exc)
                    continue
                for e in entries:
                    stamp = e.get("published_parsed")
                    if not stamp or not e.get("link") or datetime(*stamp[:6], tzinfo=timezone.utc).date() != day:
                        continue
                    out.append(Article(id=article_id(e.link), title=clean(e.title), url=e.link,
                                       published_date=day, category=category, section=category,
                                       text=self._body(e.link) or clean(e.get("summary", ""))))
        if not out and failures:
            raise NewsError("; ".join(failures))
        return out

    @staticmethod
    def _body(url: str) -> str:
        try:
            parser = _Paragraphs()
            parser.feed(http_get(url, retries=2).text)
            return clean(" ".join(parser.parts))
        except NewsError as exc:
            log.warning("article text unavailable, using the feed summary: %s", exc)
            return ""


class _Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self._in = [], False

    def handle_starttag(self, tag, attrs):
        self._in = self._in or tag == "p"

    def handle_endtag(self, tag):
        if tag == "p":
            self._in = False
            self.parts.append(" ")

    def handle_data(self, data):
        if self._in:
            self.parts.append(data)


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def make_provider(cfg: NewsConfig) -> NewsProvider:
    if cfg.provider == "guardian":
        return GuardianProvider()
    if cfg.provider == "rss":
        return RSSProvider(cfg.rss_feeds)
    from .fixture import FixtureProvider
    return FixtureProvider()
