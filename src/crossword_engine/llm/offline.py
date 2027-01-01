"""A deterministic stand-in for the LLM, for tests and key-free demos. It is NOT a language model.

It answers the same three tasks from the same payloads: extract (regex entries with fill-in-the-blank
clues), review (approves everything) and play (finds the sentence most like the clue among the texts it
was given). It runs inside the real pipeline, including the separate player process.
"""
from __future__ import annotations

import json
import re

from ..schemas import tokens
from .base import INPUT_MARKER, LLMClient


class OfflineClient(LLMClient):
    def _raw(self, system, user, schema):
        data = json.loads(user.split(INPUT_MARKER, 1)[1])
        return json.dumps(getattr(self, "_" + data["task"])(data)), {}

    def _extract(self, data):
        from ..creator.candidate_extraction import STOPWORDS
        out = []
        for a in data["articles"]:
            title = tokens(a["title"])
            sentences = re.split(r"(?<=[.!?]) ", a["text"])
            words = [w for w in dict.fromkeys(tokens(a["text"]))
                     if 4 <= len(w) <= 9 and w not in STOPWORDS]
            picks = ([w for w in words if w in title][:data["from_title"]]
                     + sorted((w for w in words if w not in title), key=lambda w: (len(w) > 7, -len(w), w))[:data["from_text"]])
            for w in picks:
                sentence = next(s for s in sentences if w in tokens(s))
                rest = [x for x in re.findall(r"[A-Za-z0-9]+", sentence) if x.upper() != w]
                clue = lambda n, step: "Missing word near " + " ".join(rest[::step][:n])    # noqa: E731
                out.append({"article_id": a["article_id"], "answer": w, "kind": "term", "familiarity": 3,
                            "evidence": sentence, "direct": clue(9, 1), "standard": clue(5, 2), "oblique": clue(3, 3)})
        return {"entries": out}

    def _review(self, data):
        return {"verdicts": [{"id": i["id"], "good_answer": True, "supported": True, "specific": True, "reason": "not reviewed offline"}
                             for i in data["items"]]}

    def _play(self, data):
        texts = list(data["headlines"])
        for a in data["articles"]:
            texts += re.split(r"(?<=[.!?]) ", a["text"])
        sentences = [tokens(t) for t in texts]
        out = []
        for c in data["clues"]:
            clue = set(tokens(c["clue"])) - {"MISSING", "WORD", "NEAR"}
            fits = re.compile(c["pattern"] + r"\Z")
            best = max(((len(clue & set(s)), w) for s in sentences for w in s
                        if fits.match(w) and w not in clue), default=(0, ""))
            out.append((best[0], {"clue_id": c["id"], "recall": "offline", "guess": best[1] if best[0] >= 2 else ""}))
        return {"guesses": [g for _, g in sorted(out, key=lambda x: -x[0])]}
