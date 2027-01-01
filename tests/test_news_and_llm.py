import json
from datetime import date

import httpx
import pytest
from pydantic import BaseModel

from conftest import DAY
from crossword_engine.creator.candidate_extraction import Entry, check, extract
from crossword_engine.creator.creator_agent import CreatorAgent, PuzzleGenerationError
from crossword_engine.learning.policy import initial_policy
from crossword_engine.llm.base import LLMClient, LLMError, TransientLLMError, inline_schema
from crossword_engine.llm.offline import OfflineClient
from crossword_engine.llm.providers import GeminiClient, OpenAICompatibleClient
from crossword_engine.news import providers
from crossword_engine.news.acquisition import NewsDesk
from crossword_engine.news.fixture import FixtureProvider
from crossword_engine.news.providers import GuardianProvider, NewsError, NewsProvider, RSSProvider
from crossword_engine.player.worker import Guesses


class Stub(NewsProvider):
    name = "fixture"

    def __init__(self, articles):
        self.articles = articles

    def fetch(self, day):
        return self.articles


def test_edition_drops_wrong_dates_duplicates_and_used(settings):
    arts = FixtureProvider().fetch(DAY)
    old = arts[0].model_copy(update={"published_date": date(2026, 12, 25)})
    twin = arts[1].model_copy(update={"id": "x", "url": arts[1].url + "?copy"})
    result = NewsDesk(settings.news, Stub([old, twin] + arts[1:])).edition(DAY, {arts[2].url})
    urls = [a.url for a in result]
    assert old.url not in urls and arts[2].url not in urls
    assert len({a.title for a in result}) == len(result)
    assert all(a.published_date == DAY for a in result)


def test_missing_news_is_an_error_not_a_substitution(settings):
    with pytest.raises(NewsError, match="refusing to use another day"):
        NewsDesk(settings.news, Stub([])).edition(DAY)


def test_unfinished_day_is_refused(settings):
    stub = Stub([])
    stub.name = "guardian"
    with pytest.raises(NewsError, match="not over yet"):
        NewsDesk(settings.news, stub).edition(date(2999, 1, 1))


def response(body, status=200):
    kw = {"content": body} if isinstance(body, bytes) else {"json": body}
    return httpx.Response(status, request=httpx.Request("GET", "http://x"), **kw)


def test_guardian_parsing(monkeypatch):
    item = {"webUrl": "https://www.theguardian.com/a", "webTitle": "A &amp; B", "sectionId": "sport",
            "webPublicationDate": "2026-12-26T09:00:00Z", "fields": {"bodyText": "Text."}, "tags": []}
    live = {**item, "webUrl": "https://www.theguardian.com/b", "tags": [{"id": "tone/minutebyminute"}]}
    updated = {**item, "webUrl": "https://www.theguardian.com/c",
               "fields": {"bodyText": "Text.", "firstPublicationDate": "2026-09-10T13:43:28Z"}}
    calls = []

    def get(url, params=None, **kw):
        calls.append(params)
        return response({"response": {"results": [item, live, updated] if "sport" in params["section"] else []}})
    monkeypatch.setattr(providers.httpx, "get", get)
    monkeypatch.delenv("GUARDIAN_API_KEY", raising=False)
    with pytest.raises(NewsError, match="GUARDIAN_API_KEY is not set"):
        GuardianProvider().fetch(DAY)
    monkeypatch.setenv("GUARDIAN_API_KEY", "k")
    arts = GuardianProvider().fetch(DAY)
    assert [(a.title, a.category, a.published_date) for a in arts] == [("A & B", "sports", DAY)]
    assert all("api-key" not in c for c in calls)
    assert all(c["from-date"] == c["to-date"] == "2026-12-26" for c in calls)


def test_rss_keeps_only_the_requested_day(monkeypatch):
    item = "<item><title>{0}</title><link>https://n.example/{0}</link><pubDate>{1}</pubDate><description>sum</description></item>"
    feed = ("<rss version='2.0'><channel>" + item.format("today", "Sat, 26 Dec 2026 08:00:00 GMT")
            + item.format("older", "Fri, 25 Dec 2026 08:00:00 GMT") + "</channel></rss>").encode()
    monkeypatch.setattr(providers.httpx, "get", lambda url, **kw: response(
        feed if url.endswith("rss") else b"<html><p>Full <b>story</b>.</p></html>"))
    arts = RSSProvider({"sports": ["https://n.example/rss"]}).fetch(DAY)
    assert [(a.title, a.text) for a in arts] == [("today", "Full story .")]


def test_http_retries_then_fails(monkeypatch):
    seen = []
    monkeypatch.setattr(providers.httpx, "get", lambda *a, **k: seen.append(1) or response({}, 429))
    with pytest.raises(NewsError, match="429"):
        providers.http_get("http://x", retries=3, sleep=lambda s: None)
    assert len(seen) == 3


# --- LLM layer ---------------------------------------------------------------------------------

class Reply(BaseModel):
    n: int


class Scripted(LLMClient):
    def __init__(self, replies, **kw):
        super().__init__("scripted", sleep=lambda s: None, **kw)
        self.replies = list(replies)

    def _raw(self, system, user, schema):
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r, {"input_tokens": 1, "output_tokens": 1}


def test_llm_recovers_from_malformed_and_transient(tmp_path):
    llm = Scripted(["not json", '{"n": "x"}', TransientLLMError("HTTP 429"), '```json\n{"n": 3}\n```'], cache_dir=tmp_path)
    assert llm.complete("s", {"a": 1}, Reply).n == 3
    assert llm.complete("s", {"a": 1}, Reply).n == 3 and llm.usage["cache_hits"] == 1


def test_llm_gives_up_after_bounded_retries():
    with pytest.raises(LLMError, match="after 5 attempts"):
        Scripted(["{}"] * 9).complete("s", {}, Reply)


def test_missing_api_key_is_explained(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMError, match="GEMINI_API_KEY is not set"):
        GeminiClient("m").complete("s", {}, Reply)


def test_provider_requests(monkeypatch):
    sent = []

    def post(url, headers, json, timeout):
        sent.append((url, headers, json))
        if "googleapis" in url:
            return response({"candidates": [{"content": {"parts": [{"text": "hm", "thought": True}, {"text": '{"n": 1}'}]}}]})
        return response({"choices": [{"message": {"content": '{"n": 2}'}}]})
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert GeminiClient("m", thinking="low").complete("s", {}, Reply).n == 1
    assert OpenAICompatibleClient("m", base_url="http://h/v1/").complete("s", {}, Reply).n == 2
    assert sent[0][1] == {"x-goog-api-key": "k"} and "k" not in sent[0][0].split("/")
    assert sent[0][2]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}
    assert sent[1][0] == "http://h/v1/chat/completions"


def test_used_up_daily_quota_stops_at_once(monkeypatch):
    calls = []
    body = {"error": {"details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or response(body, 429))
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    with pytest.raises(LLMError, match="daily request quota"):
        GeminiClient("m").complete("s", {}, Reply)
    assert len(calls) == 1


def test_schema_has_no_refs():
    assert "$ref" not in json.dumps(inline_schema(Guesses))


# --- grounding ---------------------------------------------------------------------------------

def entry(article, **kw):
    base = dict(article_id=article.id, answer="OFFICIALS", kind="term", familiarity=4,
                evidence="Officials in", direct="They promised a full review", standard="They promised a review",
                oblique="They want plans next spring")
    return Entry(**{**base, **kw})


@pytest.mark.parametrize("change,reason", [
    ({}, ""), ({"answer": "ZEBRA"}, "answer_not_in_source"), ({"answer": "NEW YORK"}, "bad_answer"),
    ({"evidence": "Officials everywhere agreed"}, "evidence_not_verbatim"),
    (dict.fromkeys(["direct", "standard", "oblique"], "They met Beyonce in town"), "clue_name_not_in_source"),
    (dict.fromkeys(["direct", "standard", "oblique"], "They met 987654 fans"), "clue_number_not_in_source"),
    (dict.fromkeys(["direct", "standard", "oblique"], "These officials made plans"), "clue_leaks_answer")])
def test_ungrounded_entries_are_rejected(edition, change, reason):
    article = edition[0]
    candidate, why = check(entry(article, **change), article)
    assert why == reason and (candidate is None) == bool(reason)


def test_one_bad_clue_does_not_sink_the_entry(edition):
    c, _ = check(entry(edition[0], oblique="Seen with Beyonce in town"), edition[0])
    assert c.clues[2] is None and c.clues[0]


def test_clues_about_the_newspaper_are_dropped(edition):
    c, _ = check(entry(edition[0], oblique="Word that opens the headline of this story"), edition[0])
    assert c.clues[2] is None and c.clues[0]


def test_failed_batches_and_empty_candidates(settings, edition):
    down = Scripted([LLMError("HTTP 400")] * 99)
    with pytest.raises(LLMError):
        extract(edition, 0.5, down, settings.creator)
    empty = Scripted(['{"entries": []}'] * 99)
    with pytest.raises(PuzzleGenerationError, match="only 0 verified candidates"):
        CreatorAgent(empty, settings.creator, 1).create("t", edition, initial_policy())


def test_rejected_clues_are_replaced(settings, edition, draft):
    victim = draft.puzzle.words[0]

    class Picky(OfflineClient):
        def _review(self, data):
            out = super()._review(data)
            for item, v in zip(data["items"], out["verdicts"]):
                v["supported"] = item["clue"] != victim.clue
            return out
    d = CreatorAgent(Picky("x"), settings.creator, 1).create("t", edition, initial_policy())
    assert victim.clue not in [w.clue for w in d.puzzle.words]
    assert d.stats["clues_sent_back"][0]["answer"] == victim.answer


def test_a_poor_answer_is_dropped_with_all_its_clues(settings, edition, draft):
    victim = draft.puzzle.words[0]

    class Picky(OfflineClient):
        def _review(self, data):
            out = super()._review(data)
            for item, v in zip(data["items"], out["verdicts"]):
                v["good_answer"] = item["answer"] != victim.answer
            return out
    d = CreatorAgent(Picky("x"), settings.creator, 1).create("t", edition, initial_policy())
    assert victim.answer not in [w.answer for w in d.puzzle.words]


def test_a_skipped_clue_is_reviewed_again(settings, edition):
    asked = []

    class Forgetful(OfflineClient):
        def _review(self, data):
            out = super()._review(data)
            asked.append([i["id"] for i in data["items"]])
            return {"verdicts": out["verdicts"][:-1]} if len(asked) == 1 else out
    CreatorAgent(Forgetful("x"), settings.creator, 1).create("t", edition, initial_policy())
    assert asked[1] == asked[0][-1:]
