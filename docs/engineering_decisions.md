# Engineering decisions

| Decision | Chosen | Rejected, and why |
|---|---|---|
| Learning method | Bayesian logistic model, refitted each round | Reinforcement learning or bandits: five rounds are far too few. An LLM rewriting its own prompt: cannot be measured or explained, and drifts |
| Grid | Randomised construction with restarts, then remove-and-refill | LLM-drawn grids: unreliable. Exact constraint solver: finds *a* grid, but the need is many valid grids to choose from by difficulty |
| News | The Guardian's archive API | RSS only: holds a day or two, so five past days are unreachable. Scraping: fragile |
| Models | Gemini 3.5 Flash-Lite for both, more thinking for the creator | Gemini 3.8 Flash as creator, the first plan: its free tier was reported as about 20 requests a day, and training needs more than 30 creator calls |
| Orchestration | Plain Python | LangGraph, LangChain: the flow is one fixed loop, so a framework adds dependencies and no capability |
| Clues | Written in the same call as answers, at three levels | A separate clue call: resends the same articles. Three levels also give the learner a difficulty dial that costs no extra call |

## Preventing answer leakage

1. The player runs in a **separate process**, started in an empty temporary folder with an allow-list of environment variables.
2. It accepts one message type, `PlayerView`, which has **no field** for answers, topics, sources or scores and rejects unknown fields.
3. The referee masks the grid. Only letters of words already solved by that persona are shown.
4. The edition is fixed before the creator runs and sorted by a hash of the URL, so its contents and order carry no hint.
5. Creator and player have separate response caches. Each player call is stateless.
6. A hash of the player's code, prompt, model and settings is checked before every round and again in the final run.
7. No clue may contain another answer from the same puzzle.

This guards against accidental leakage. It is not a security sandbox: a hostile process could still read the disk.

In the other direction, the creator learns whether each attempt was right, wrong or blank. It never sees what was guessed.

## Grounding and hallucinations

The LLM's output is treated as a proposal. Code requires the answer to be a word of the article, the evidence
quote to appear in it word for word, and every number and name in a clue to be there too. An LLM reviewer then
judges whether the clue describes that answer. Code cannot prove that a paraphrase is true, so a subtle
misreading can still get through.

## How the learner works

`P(solve) = sigmoid(theta · x)` with a Gaussian prior on `theta`. The prior was set by reasoning before any puzzle was
played. After each round the posterior is refitted on all attempts so far (Laplace approximation). Words a
persona never reached after giving up are left out, because they are unknown rather than missed.

From the posterior, the exact distribution of each persona's score is computed, including the give-up rule, and averaged over
24 posterior samples. The value of a puzzle is the mean chance that a persona lands on 5 or 6.

- `derive_brief` evaluates every mix of headline words, body-only words per topic and clue level, and keeps the best as the plan.
- Grid search uses the same value to compare real layouts.

Small bonuses for topic variety, familiar answers and crossings break ties in favour of puzzles that are nicer to solve.

## Does the learning rule work?

`scripts/simulate_learning.py`, 30 repeats, simulated players with known behaviour. Mean distance from target in
words over rounds 4 to 6, lower is better:

| Simulated player | Learner | Never updates |
|---|---|---|
| Stronger than the prior expects | 0.65 ± 0.05 | 1.12 ± 0.04 |
| Weaker than the prior expects | 1.09 ± 0.09 | 1.57 ± 0.08 |
| Exactly as the prior expects | 0.53 ± 0.05 | 0.48 ± 0.05 |

Learning helps when the starting beliefs are wrong and costs almost nothing when they are right. About half a word
of distance remains even with correct beliefs, because solving is random. So the scores of any single run can move
the wrong way by chance, and the real run is judged on prediction loss as well.

This is a test of the algorithm, not evidence about the real creator.

## What the real run showed

No measurable improvement; the numbers are in the README. Two causes are visible in the data:

- **The starting beliefs were already close.** Over five rounds the untrained policy expected 38.8 of 48 solves on words a
  persona had read about, and 40 happened. For words seen only in a headline it expected 31.3 of 45, and 33 happened. Its clear error was
  words the persona had not seen at all: 8.0 of 26 expected, 3 solved. The simulation above shows that learning gains nothing when beliefs start out right.
- **The player is noisy.** It runs at the provider's default temperature. Identical puzzles gave scores up to 5 words apart.

Clue rules were tightened before round 1 on December 19 and 20, days outside the experiment. Nothing was edited during the five rounds.

## Alternatives for the player

One call per guess would be closest to a person but needs 24 calls per puzzle. One call for all eight words would
ignore crossing letters. Three guesses per turn keeps crossings useful with at most 9 calls.

The player writes a short `recall` note before each guess. In a development check with a small local model (Qwen3 4B, made-up news),
the first prompt left every clue blank even when the answer was in an article it had read; asking for the note first
fixed that. This was settled before training, on a day outside the experiment. `recall` stays in the player process
and is never sent to the creator.
