# Training report


Creator `gemini-3.5-flash-lite`, player `gemini-3.5-flash-lite`, player fingerprint `5b8c4438aeeb88b5`, seed 20270103. Target is 5 or 6 words solved per persona.

| Round | News date | Policy | Sports | Entertainment | Current affairs | Distance from target | Prediction loss (untrained) |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-21 | v0 | 6 | 6 | 4 | 0.33 | 0.377 (0.377) |
| 2 | 2026-12-22 | v1 | 5 (gave up) | 5 | 6 | 0.0 | 0.412 (0.416) |
| 3 | 2026-12-23 | v2 | 5 | 5 | 4 | 0.33 | 0.435 (0.445) |
| 4 | 2026-12-24 | v3 | 7 | 7 | 4 | 1.0 | 0.408 (0.435) |
| 5 | 2026-12-25 | v4 | 5 | 6 | 6 | 0.0 | 0.546 (0.561) |

Prediction loss is measured before the creator sees the result; lower is better. In round 1 the policy is the untrained one, so the two numbers match.

## Round 1: 2026-12-21

- sports_fan solved 6 (on_target): 3 of 3 answers they had read about in full, 2 of 2 answers seen only in a headline, 1 of 3 answers missing from everything they read
- entertainment_fan solved 6 (on_target): 3 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read
- current_affairs_fan solved 4 (too_hard): 4 of 4 answers they had read about in full, 0 of 4 answers missing from everything they read
- 7 of 8 misses were blanks (no idea), 1 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `plan.clue_level`: standard to direct (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `belief.base`: -0.5 to -1.08 (attempts where this applies: 16 of 24 solved, 15.5 expected)
- `belief.read_article`: 1.5 to 2.12 (attempts where this applies: 10 of 10 solved, 8.3 expected)
- `belief.in_headline`: 1.0 to 1.8 (attempts where this applies: 12 of 12 solved, 9.6 expected)
- `belief.clue_obliqueness`: -0.6 to -0.32 (attempts where this applies: 2 of 6 solved, 2.1 expected)
- `belief.familiarity`: 0.4 to 0.68 (attempts where this applies: 15 of 18 solved, 12.9 expected)
- `belief.length`: 0.0 to 0.13 (attempts where this applies: 5 of 6 solved, 4.0 expected)
- `belief.crossings`: 0.3 to 0.43 (attempts where this applies: 12 of 15 solved, 10.6 expected)
- `belief.sports_fan`: 0.0 to 0.16 (attempts where this applies: 6 of 8 solved, 5.0 expected)
- `belief.current_affairs_fan`: 0.0 to -0.32 (attempts where this applies: 4 of 8 solved, 5.2 expected)

Next round: closer to target.

## Round 2: 2026-12-22

- sports_fan solved 5 (on_target): 2 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read; gave up with 0 words untried
- entertainment_fan solved 5 (on_target): 3 of 3 answers they had read about in full, 2 of 2 answers seen only in a headline, 0 of 3 answers missing from everything they read
- current_affairs_fan solved 6 (on_target): 2 of 2 answers they had read about in full, 3 of 4 answers seen only in a headline, 1 of 2 answers missing from everything they read
- 5 of 8 misses were blanks (no idea), 3 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.in_headline`: 1.8 to 1.55 (attempts where this applies: 13 of 15 solved, 13.2 expected)
- `belief.length`: 0.13 to 0.34 (attempts where this applies: 9 of 9 solved, 7.9 expected)
- `belief.sports_fan`: 0.16 to 0.02 (attempts where this applies: 5 of 8 solved, 5.6 expected)
- `belief.current_affairs_fan`: -0.32 to -0.12 (attempts where this applies: 6 of 8 solved, 5.1 expected)

Next round: further from target.

## Round 3: 2026-12-23

- sports_fan solved 5 (on_target): 1 of 2 answers they had read about in full, 4 of 4 answers seen only in a headline, 0 of 2 answers missing from everything they read
- entertainment_fan solved 5 (on_target): 2 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read
- current_affairs_fan solved 4 (too_hard): 3 of 4 answers they had read about in full, 1 of 1 answers seen only in a headline, 0 of 3 answers missing from everything they read
- 5 of 10 misses were blanks (no idea), 5 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.base`: -1.07 to -1.18 (attempts where this applies: 14 of 24 solved, 15.3 expected)
- `belief.read_article`: 2.03 to 1.39 (attempts where this applies: 6 of 9 solved, 7.9 expected)
- `belief.clue_obliqueness`: -0.35 to -0.66 (attempts where this applies: 0 of 6 solved, 1.1 expected)
- `belief.crossings`: 0.35 to 0.13 (attempts where this applies: 10 of 12 solved, 10.3 expected)
- `belief.current_affairs_fan`: -0.12 to -0.24 (attempts where this applies: 4 of 8 solved, 5.0 expected)

Next round: further from target.

## Round 4: 2026-12-24

- sports_fan solved 7 (too_easy): 2 of 2 answers they had read about in full, 4 of 4 answers seen only in a headline, 1 of 2 answers missing from everything they read
- entertainment_fan solved 7 (too_easy): 3 of 3 answers they had read about in full, 4 of 4 answers seen only in a headline, 0 of 1 answers missing from everything they read
- current_affairs_fan solved 4 (too_hard): 2 of 3 answers they had read about in full, 2 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read
- 4 of 6 misses were blanks (no idea), 2 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `plan.headline_words`: 5 to 6 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.sports`: 1 to 0 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.entertainment`: 1 to 0 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.current_affairs`: 1 to 2 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `belief.base`: -1.18 to -1.03 (attempts where this applies: 18 of 24 solved, 16.6 expected)
- `belief.read_article`: 1.39 to 1.28 (attempts where this applies: 7 of 8 solved, 6.9 expected)
- `belief.clue_obliqueness`: -0.66 to -0.52 (attempts where this applies: 2 of 6 solved, 1.0 expected)
- `belief.length`: 0.42 to 0.31 (attempts where this applies: 10 of 12 solved, 10.5 expected)
- `belief.sports_fan`: 0.07 to 0.23 (attempts where this applies: 7 of 8 solved, 5.5 expected)
- `belief.entertainment_fan`: 0.07 to 0.2 (attempts where this applies: 7 of 8 solved, 5.7 expected)
- `belief.current_affairs_fan`: -0.24 to -0.51 (attempts where this applies: 4 of 8 solved, 5.4 expected)

Next round: closer to target.

## Round 5: 2026-12-25

- sports_fan solved 5 (on_target): 1 of 2 answers they had read about in full, 4 of 4 answers seen only in a headline, 0 of 2 answers missing from everything they read
- entertainment_fan solved 6 (on_target): 2 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 1 of 2 answers missing from everything they read
- current_affairs_fan solved 6 (on_target): 2 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 1 of 2 answers missing from everything they read
- 2 of 7 misses were blanks (no idea), 5 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.read_article`: 1.28 to 0.73 (attempts where this applies: 5 of 8 solved, 6.9 expected)
- `belief.in_headline`: 1.51 to 1.88 (attempts where this applies: 14 of 15 solved, 12.2 expected)
- `belief.clue_obliqueness`: -0.52 to -0.31 (attempts where this applies: 2 of 6 solved, 1.2 expected)
- `belief.length`: 0.31 to 0.21 (attempts where this applies: 3 of 3 solved, 2.2 expected)
- `belief.sports_fan`: 0.23 to 0.11 (attempts where this applies: 5 of 8 solved, 5.5 expected)
- `belief.current_affairs_fan`: -0.51 to -0.4 (attempts where this applies: 6 of 8 solved, 4.8 expected)

Next round: training ends here.
