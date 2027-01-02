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
python scripts/train.py --submission 2027-01-03 --out my-run            # five rounds, one command, no input
python scripts/generate_final.py --submission 2027-01-03 --out my-run   # final-1, final-2, final-3
python scripts/validate_outputs.py my-run                               # original checker plus stricter checks
```

`--out` keeps your run apart from the submitted one in `outputs/`. Without it `train.py` stops, because that folder already holds a finished run.

To check the submitted puzzles, with no keys:

```bash
python check_puzzle.py outputs/final/final-1.json outputs/final/final-2.json outputs/final/final-3.json
python scripts/audit_submission.py                 # grid, plays, dates and improvement log
```

The submitted run used `train.py --submission 2027-01-03 --training-start 2026-12-21`. `--submission` sets the dates: the final puzzles use the three days before it, and training uses the five days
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
headline, and full articles only for its category. Each turn the model is asked three times and the most common
guess counts, which makes the player a little steadier. Three guesses are written in per turn, so later guesses see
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
| `outputs/noise.json` | Replays of both final-1 puzzles, from `scripts/replay_noise.py` |
| `runs/run-1/` | The first complete run, with `noise.json` (replays of its puzzles) |
| `docs/evidence/` | Trial puzzles and player noise measurements from December 19 and 20 |
| `*.details.json` | Per-attempt records, predictions, word traits, LLM usage |

## Is the improvement real?

**Not measurably.** There were two complete runs on real Guardian news on January 1, 2027, with Gemini 3.5 Flash-Lite for both agents.
Both are kept in full. Run 2 (`outputs/`) makes the final puzzles; run 1 is in `runs/run-1`.

| Round | Run 1: sports, entertainment, current affairs | Distance | Run 2: sports, entertainment, current affairs | Distance |
|---|---|---|---|---|
| 1 | Dec 26: 5, 2, 5 | 1.00 | Dec 21: 6, 6, 4 | 0.33 |
| 2 | Dec 27: 5, 6, 6 | 0.00 | Dec 22: 5, 5, 6 | 0.00 |
| 3 | Dec 28: 6, 4, 6 | 0.33 | Dec 23: 5, 5, 4 | 0.33 |
| 4 | Dec 29: 5, 7, 6 | 0.33 | Dec 24: 7, 7, 4 | 1.00 |
| 5 | Dec 30: 3, 5, 5 | 0.67 | Dec 25: 5, 6, 6 | 0.00 |

Distance is the mean number of words away from the 5 to 6 target.

- **No trend.** Scores on target: 11 of 15 in run 1, 10 of 15 in run 2.
- **Prediction.** In run 1 the trained policy predicted the player slightly worse than the untrained one (loss 0.026 higher, standard error 0.020).
  In run 2 it was slightly better (0.014 lower, standard error 0.027). Neither is distinguishable from zero. `python scripts/compare_runs.py runs/run-1 outputs` recomputes this.
- **Unseen days.** Scores are sports, entertainment, current affairs. The trained creator did not beat the untrained one:

  | Final puzzle | Trained (submitted) | Untrained |
  |---|---|---|
  | final-1, December 31 | 3, 3, 5 | 6, 6, 6 |
  | final-2, January 1 | 5, 5, 7 | 6, 6, 4 |

  Replaying both final-1 puzzles twice gave nearly the same scores, so that gap is real for that day. In run 1, December 31 was 4, 3, 5 against 4, 4, 7.

[docs/learning_investigation.md](docs/learning_investigation.md) explains why training did not help.

**Why there are two runs.** After run 1, replaying one unchanged puzzle gave the entertainment fan 2, 5, 7 and 3, so
chance hid any learning. Run 2 changed the player (each answer is now the majority of three replies), the clue and answer rules, and the
training days. These were settled on December 19 and 20, outside both runs, and frozen before round 1. Because the
player changed, scores in the two runs are not directly comparable. December 31 had already been used for run 1's final puzzle, so for the
project as a whole it is not a fresh day. The run 2 creator had not seen it.

The project measures improvement in three ways:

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

A puzzle takes about 5 creator calls for reading, 1 or more for clue review, and at most 27 player calls
(9 turns, three votes each). It takes about five minutes on the free tier, which allows 500 Flash-Lite requests a day. The default uses Flash-Lite for both agents because the free tier for Gemini 3.8 Flash was reported as about 20 requests a day, too few for
five rounds. With a paid key, a larger `creator_model` should write better clues.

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
- The Guardian gives an updated article a new publication date. In the two runs, 3 of 80 training answers and one answer in run 1's final-1 came from stories
  first published earlier and updated on the news date. Since final-2 the first publication date must match too. The submitted final-1 is not affected.
- Creator and player use the same model, so the player may find the creator's wording easier than a person would.
- News can be grim, and nothing filters it: final-1 has a clue about the Epstein case.
- Some clues are still vague or clumsy. The automatic reviewer uses the same small model and lets some through.
- An LLM player knows more than a real fan and never gets bored. See the one-page note.
- LLM output varies between uncached runs, so a fresh run will not reproduce the same puzzles. Grid search, learning and
  scoring are deterministic given the same LLM output.
