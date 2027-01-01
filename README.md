# Self-improving news crossword engine

Two agents. The **creator** turns one day's news into a 9×9 crossword with 8 connected words. The **player**
solves it as three fixed personas. After each puzzle the creator updates its own model of how hard things
are for each persona and uses it to build the next one. The target is for every persona to solve 5 or 6 of the 8 words.

- Why things are built this way: [docs/engineering_decisions.md](docs/engineering_decisions.md)
- Every requirement and its evidence: [docs/requirement_audit.md](docs/requirement_audit.md)

## Quick start

Needs Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                                               # offline, no keys, under a minute
```

Try the whole loop with no keys. This uses made-up news and a heuristic instead of an LLM, and labels its reports that way:

```bash
python scripts/train.py --submission 2027-01-03 --news fixture --llm offline --out /tmp/demo
python scripts/generate_final.py --submission 2027-01-03 --news fixture --llm offline --out /tmp/demo
```

For the real thing, copy `.env.example` to `.env` and add two free keys: [Gemini](https://aistudio.google.com/apikey)
and [The Guardian](https://open-platform.theguardian.com/access/). Then:

```bash
python scripts/train.py --submission 2027-01-03            # five rounds, one command, no input
python scripts/generate_final.py --submission 2027-01-03   # final-1, final-2, final-3
python scripts/validate_outputs.py                         # original checker plus stricter checks
python check_puzzle.py outputs/final/final-1.json outputs/final/final-2.json outputs/final/final-3.json
```

`--submission` sets the dates: the final puzzles use the three days before it, and training uses the five days
before those. A day that is not over yet (UTC) is refused, because its news is incomplete. If the last day is
not over, run `generate_final.py` with `--only 1 --only 2` first and `--only 3` later. `train.py --resume`
continues an interrupted run. Starting over needs a new `--out` folder, so a run is never overwritten.

## How it works

```mermaid
flowchart TB
    subgraph parent["Main process"]
        N["News desk<br/>one day, strict date filter"] --> E["Daily edition<br/>up to 30 articles"]
        E --> X["Creator LLM<br/>answers, evidence, 3 clues each"]
        X --> V["Code checks<br/>answer and evidence in article, no leaks"]
        V --> G["Grid search<br/>deterministic, scored by policy"]
        G --> R["Clue review<br/>LLM, then independent validator"]
        R -- "clue rejected" --> G
        R --> F["Referee<br/>holds the answers"]
        F --> L["Learner<br/>Bayesian update"]
        L --> P[("creator_state.json<br/>policy v0 to v5")]
        P --> X
        P --> G
    end
    subgraph child["Separate process, one per persona"]
        A["Player LLM<br/>fixed prompt and model"]
    end
    F -- "masked grid, clues, headlines,<br/>full text of own category" --> A
    A -- "ranked guesses" --> F
```

**News.** `GuardianProvider` reads the Guardian's dated archive; `RSSProvider` reads live feeds; both implement
`NewsProvider.fetch(day)`. The news desk drops articles with the wrong date, duplicates, very short pieces and
anything used in an earlier round. It raises an error if fewer than three articles remain in any persona's
category. It never fills in from another day. The edition is picked without the creator, so the articles the
player sees say nothing about which answers were chosen.

**Creating a puzzle.** One LLM call per six articles returns answers, a word-for-word evidence quote and three
clues (direct, standard, oblique). Code then rejects any entry whose answer or quote is not in the article, and
any clue that gives the answer away or contains a name or number the article lacks. Grid search samples up to
1,200 valid layouts, improves the best ones, and keeps the one the policy rates most likely to hit the target.
An LLM reviewer then checks that each clue is supported and specific. A rejected clue is removed and the search runs again.

**Playing.** Each persona is its own operating-system process. It receives a masked grid, the clues, every
headline, and full articles only for its category. Three guesses are written in per turn, so later guesses see
crossing letters. A wrong or empty guess is a miss and is not retried. Play stops at 3, 4 or 6 misses in a row.

**Learning.** The policy is a Bayesian logistic model of P(persona solves word). Its inputs are whether the persona
read the article, whether the answer is in a headline, clue obliqueness, familiarity, length, crossings, and a
term per persona. After each round it is refitted on every attempt so far. The new policy changes two things
in the next puzzle: the plan given to the creator (headline words versus body-only words per topic, and clue
level) and the score that picks the grid.

## Output

| Path | Contents |
|---|---|
| `outputs/improvement_log.json` | One entry per round: scores, findings, what changed and why, whether the next round was closer |
| `outputs/training_report.md` | The same, readable |
| `outputs/creator_state.json` | The creator's memory: current policy, every earlier policy, all observations |
| `outputs/training/train-N.json` | The five training puzzles with plays |
| `outputs/final/final-N.json` | **The three puzzles to submit** |
| `outputs/final_untrained/` | The same three days made by the untrained policy v0, for comparison |
| `outputs/final_report.md` | Trained against untrained |
| `*.details.json` | Per-attempt records, predictions, word traits, LLM usage |

## Is the improvement real?

Three scores per round are very noisy, so the project measures improvement in three ways:

1. **Distance from target** per round, in the improvement log.
2. **Prediction loss.** Before each puzzle is played, the current policy and the untrained one both predict every
   attempt. Lower loss for the current policy means it learned something true about the players.
3. **Trained against untrained** on the same unseen days, in the final report.

`python scripts/simulate_learning.py` also checks the learning rule against simulated players whose true
behaviour is known. See [engineering decisions](docs/engineering_decisions.md#does-the-learning-rule-work) for its results.

## Changing the model or the news source

Set `llm.provider` in `config/settings.yaml`. `gemini` is the default. `openai_compatible` works with any
`/chat/completions` server, such as Ollama, Groq or OpenRouter; set `base_url` and the two model names. A new news source
needs one class with a `fetch(day)` method. Responses are cached in `.cache/llm`, so repeating a run with the same
settings costs no calls.

A puzzle takes about 5 creator calls for reading, 1 or more for clue review, and at most 9 player calls.

## Tests

`pytest` runs offline with made-up news, mocked HTTP and scripted model replies. It covers grid rules, connectivity,
numbering, grounding, persona access, miss limits, leakage, learning updates, state, resume, the full
five-round run, final output and the exact schema, plus failures such as missing news, malformed replies and
impossible grids.

## Known limitations

- The Guardian is British, so the cricket, film and politics lean that way.
- Answers are single words of 3 to 9 letters, because the grid is 9 wide. Names such as "New York" are left out.
- "Politics, business, tech" is read strictly: world, science and UK general news count as "other", headlines only.
- Five rounds give at most 120 attempts. That calibrates a small model; it cannot prove a trend in the scores.
- An LLM player knows more than a real fan and never gets bored. See the one-page note.
- LLM output varies between uncached runs, so a fresh run will not reproduce the same puzzles. Grid search, learning and
  scoring are deterministic given the same LLM output.
