# Training report


Creator `gemini-3.5-flash-lite`, player `gemini-3.5-flash-lite`, player fingerprint `138b1d4bdc56d432`, seed 20270103. Target is 5 or 6 words solved per persona.

| Round | News date | Policy | Sports | Entertainment | Current affairs | Distance from target | Prediction loss (untrained) |
|---|---|---|---|---|---|---|---|
| 1 | 2026-12-26 | v0 | 5 (gave up) | 2 (gave up) | 5 | 1.0 | 0.525 (0.525) |
| 2 | 2026-12-27 | v1 | 5 | 6 | 6 | 0.0 | 0.559 (0.484) |
| 3 | 2026-12-28 | v2 | 6 | 4 (gave up) | 6 | 0.33 | 0.351 (0.389) |
| 4 | 2026-12-29 | v3 | 5 | 7 | 6 | 0.33 | 0.462 (0.439) |
| 5 | 2026-12-30 | v4 | 3 (gave up) | 5 | 5 | 0.67 | 0.624 (0.578) |

Prediction loss is measured before the creator sees the result; lower is better. In round 1 the policy is the untrained one, so the two numbers match.

## Round 1: 2026-12-26

- sports_fan solved 5 (on_target): 4 of 4 answers they had read about in full, 1 of 1 answers seen only in a headline, 0 of 3 answers missing from everything they read; gave up with 0 words untried
- entertainment_fan solved 2 (too_hard): 1 of 2 answers they had read about in full, 1 of 4 answers seen only in a headline, 0 of 2 answers missing from everything they read; gave up with 0 words untried
- current_affairs_fan solved 5 (on_target): 2 of 2 answers they had read about in full, 3 of 4 answers seen only in a headline, 0 of 2 answers missing from everything they read
- 8 of 12 misses were blanks (no idea), 4 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `plan.headline_words`: 5 to 6 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.sports`: 1 to 0 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.entertainment`: 1 to 2 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.current_affairs`: 1 to 0 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.clue_level`: standard to direct (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `belief.base`: -0.5 to -1.13 (attempts where this applies: 12 of 24 solved, 14.2 expected)
- `belief.read_article`: 1.5 to 2.0 (attempts where this applies: 7 of 8 solved, 6.2 expected)
- `belief.in_headline`: 1.0 to 0.83 (attempts where this applies: 10 of 15 solved, 11.1 expected)
- `belief.sports_fan`: 0.0 to 0.1 (attempts where this applies: 5 of 8 solved, 4.8 expected)
- `belief.entertainment_fan`: 0.0 to -0.44 (attempts where this applies: 2 of 8 solved, 4.7 expected)
- `belief.current_affairs_fan`: 0.0 to 0.24 (attempts where this applies: 5 of 8 solved, 4.7 expected)

Next round: closer to target.

## Round 2: 2026-12-27

- sports_fan solved 5 (on_target): 2 of 4 answers they had read about in full, 2 of 2 answers seen only in a headline, 1 of 2 answers missing from everything they read
- entertainment_fan solved 6 (on_target): 4 of 5 answers they had read about in full, 2 of 2 answers seen only in a headline, 0 of 1 answers missing from everything they read
- current_affairs_fan solved 6 (on_target): 2 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 1 of 2 answers missing from everything they read
- 4 of 7 misses were blanks (no idea), 3 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.read_article`: 2.0 to 1.21 (attempts where this applies: 8 of 12 solved, 9.6 expected)
- `belief.in_headline`: 0.83 to 1.33 (attempts where this applies: 14 of 15 solved, 10.5 expected)
- `belief.familiarity`: 0.36 to 0.63 (attempts where this applies: 17 of 18 solved, 12.4 expected)
- `belief.length`: 0.02 to 0.42 (attempts where this applies: 9 of 9 solved, 5.8 expected)
- `belief.crossings`: 0.24 to 0.46 (attempts where this applies: 11 of 15 solved, 10.4 expected)
- `belief.sports_fan`: 0.1 to -0.02 (attempts where this applies: 5 of 8 solved, 5.0 expected)

Next round: further from target.

## Round 3: 2026-12-28

- sports_fan solved 6 (on_target): 2 of 2 answers they had read about in full, 4 of 5 answers seen only in a headline, 0 of 1 answers missing from everything they read
- entertainment_fan solved 4 (too_hard): 4 of 4 answers they had read about in full, 0 of 2 answers seen only in a headline, 0 of 2 answers missing from everything they read; gave up with 0 words untried
- current_affairs_fan solved 6 (on_target): 3 of 3 answers they had read about in full, 3 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read
- 2 of 8 misses were blanks (no idea), 6 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.base`: -1.16 to -1.36 (attempts where this applies: 16 of 24 solved, 15.9 expected)
- `belief.read_article`: 1.21 to 1.63 (attempts where this applies: 9 of 9 solved, 7.6 expected)
- `belief.crossings`: 0.46 to 0.62 (attempts where this applies: 12 of 15 solved, 10.8 expected)
- `belief.sports_fan`: -0.02 to 0.09 (attempts where this applies: 6 of 8 solved, 5.2 expected)
- `belief.entertainment_fan`: -0.35 to -0.56 (attempts where this applies: 4 of 8 solved, 5.2 expected)

Next round: same distance.

## Round 4: 2026-12-29

- sports_fan solved 5 (on_target): 3 of 4 answers they had read about in full, 2 of 2 answers seen only in a headline, 0 of 2 answers missing from everything they read
- entertainment_fan solved 7 (too_easy): 4 of 4 answers they had read about in full, 3 of 3 answers seen only in a headline, 0 of 1 answers missing from everything they read
- current_affairs_fan solved 6 (on_target): 1 of 1 answers they had read about in full, 4 of 5 answers seen only in a headline, 1 of 2 answers missing from everything they read
- 5 of 6 misses were blanks (no idea), 1 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `belief.base`: -1.36 to -1.19 (attempts where this applies: 18 of 24 solved, 16.0 expected)
- `belief.familiarity`: 0.62 to 0.5 (attempts where this applies: 17 of 21 solved, 15.6 expected)
- `belief.sports_fan`: 0.09 to -0.07 (attempts where this applies: 5 of 8 solved, 5.5 expected)
- `belief.entertainment_fan`: -0.56 to -0.38 (attempts where this applies: 7 of 8 solved, 5.1 expected)

Next round: further from target.

## Round 5: 2026-12-30

- sports_fan solved 3 (too_hard): 2 of 4 answers they had read about in full, 1 of 2 answers seen only in a headline, 0 of 1 answers missing from everything they read; gave up with 1 words untried
- entertainment_fan solved 5 (on_target): 3 of 3 answers they had read about in full, 2 of 4 answers seen only in a headline, 0 of 1 answers missing from everything they read
- current_affairs_fan solved 5 (on_target): 3 of 3 answers they had read about in full, 2 of 3 answers seen only in a headline, 0 of 2 answers missing from everything they read
- 2 of 10 misses were blanks (no idea), 8 were wrong guesses (clue pointed elsewhere)

Changed for the next puzzle:

- `plan.body_only_words.sports`: 0 to 1 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `plan.body_only_words.entertainment`: 2 to 1 (best predicted chance of all three personas landing on 5 or 6 under the updated beliefs below)
- `belief.base`: -1.19 to -1.08 (attempts where this applies: 13 of 23 solved, 15.4 expected)
- `belief.in_headline`: 1.35 to 1.05 (attempts where this applies: 11 of 17 solved, 13.8 expected)
- `belief.clue_obliqueness`: -0.47 to -0.62 (attempts where this applies: 2 of 6 solved, 1.6 expected)
- `belief.sports_fan`: -0.07 to -0.18 (attempts where this applies: 3 of 7 solved, 4.7 expected)
- `belief.entertainment_fan`: -0.38 to -0.27 (attempts where this applies: 5 of 8 solved, 5.0 expected)

Next round: training ends here.
