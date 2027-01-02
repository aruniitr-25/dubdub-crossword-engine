# Why did training not help?

Written on January 1, 2027, after both runs and before final-2 and final-3. It uses the saved data of both runs; nothing in them was changed.
`python scripts/analyse_learning.py` recomputes the numbers, and `--designs` the comparison in question 2.

**Short answer.** The learning loop runs as designed, but its updates are too small, and five rounds too few, to make better
puzzles than the untrained creator. That is a limit of the method on this task, not just bad luck.

## 1. Why did the trained creator do worse on December 31?

Mostly two bad clues, not the difficulty plan. All three personas missed RANCH and PLANS, although both words are in the
headline of their own story, where personas normally solve 84%. The RANCH clue opens with "Zorro property", and all three answered ZORRO. The PLANS clue
("Prime minister's 2027 roadmap focused on the cost of living") got three different wrong guesses.

Given what each persona had seen, the measured solve rates predicted 5.4, 5.4 and 6.3 words. The scores were 3, 3 and 5; for the first two, a score
that low has about a 3% chance. The untrained puzzle was predicted at 5.5, 5.6 and 5.4 and scored 6, 6, 6. So on paper the two puzzles were about equally
hard. The creator learns from solved or missed only, so it cannot tell a misleading clue from a hard word.

## 2. Do updates change the puzzles?

The plan changes, but the puzzles hardly do. In this test the same candidate words are given to both policies (five days, two random seeds each):

| | Untrained | Untrained, other seed | Trained |
|---|---|---|---|
| Direct clues | 3.8 | 4.2 | 4.5 |
| Headline words | 4.9 | 5.0 | 5.7 |
| Words shared with the untrained puzzle | 8.0 | 1.9 | 1.8 |
| Chance of a score of 5 or 6 | 0.654 | 0.687 | 0.675 |

Training gives slightly more direct clues and headline words. Its effect on the chance of hitting the target is no larger than that of changing the random seed.

## 3. Are persona scores used correctly to set clue difficulty?

The direction is right, and no sign or bookkeeping error was found. There are three weaknesses:

- **A modelling mistake.** The creator counts a word as "read" if it appears in *any* article the persona read, or in any headline, even when the clue is about a
  different story. This affected 11 of 215 attempts: 8.6 solves were expected and 2 happened.
- **Clue level is mixed up with access.** 50 of the 63 oblique clues were for words the persona had seen nowhere in that story. Where the persona had seen the story,
  12 of 13 oblique clues were solved. So "oblique clues are harder" is mostly "unseen words are harder".
- **One setting for everyone.** All personas share one clue-level effect; only their general strength is learned separately.

## 4. Is there enough training data?

No. Five rounds give about 120 attempts, and they share 40 words. Fitting on nine of the ten rounds and predicting the tenth is no better than not training: loss changes by
-0.015 (standard error 0.012, negative is worse). Learning from one run and predicting the other is also worse, in both directions (-0.023 and -0.042).

The room for improvement is small too. What decides a score is mostly how many words the persona has seen nowhere. The best case, two such
words, gives a 76% chance of 5 or 6. The ten training puzzles averaged 62% and 66%. Showing a gain of that size reliably would take
roughly 90 puzzles for each creator.

## 5. Were trained and untrained creators tested under the same conditions?

Same day, same 30 articles, same player (checked by fingerprint), same excluded words, same starting seed, one play each. Two differences remain:

- The trained plan asks for a different mix of headline and text words, so the model is asked separately and returns different candidates and clues. That is part of what
  is being compared, but it also adds chance.
- Each puzzle was played once. A play repeated on the same puzzle can move by a word or two, and by more in run 1.

So the comparison is fair but very noisy: one puzzle per creator cannot rank them.

*Added January 2.* Both December 31 puzzles were then played twice more by the same player (`outputs/noise.json`). The trained one scored 3, 3, 4 and
3, 3, 6, after 3, 3, 5. The untrained one scored 6, 6, 6 and 6, 5, 6, after 6, 6, 6. So the gap on that day was not luck in the playing: the trained puzzle really was harder,
which fits the two misleading clues in question 1. What varies by chance is mostly which words and clues a puzzle ends up with. On January 1 the two creators were
equally close to target (5, 5, 7 trained and 6, 6, 4 untrained).

## 6. Did any single metric improve?

No performance metric improved reliably. Checked: scores on target, distance from target, prediction loss overall, prediction loss on seen and unseen words.
Run 2's loss was 0.014 lower with training, but the standard error is 0.027, and run 1 went the other way.

One lesson the creator acted on does hold up. In both runs it switched from standard to direct clues after round 1. Where a persona had seen the story, direct
clues were solved 85 of 90 times and standard ones 50 of 65. This was found by looking at the data afterwards, and attempts on the same word are not independent, so it
is a supported observation and not proof. It shows that one decision was sensible. It does not show that the puzzles got better.

## What was changed as a result

Nothing in the creator, the player or the settings. The modelling mistake in question 3 is real, but correcting it in the same test (a one-off check, not in the script) gave 0.687 for the untrained
policy and 0.651 for the trained one, so no gain can be claimed. Changing the creator now would also mean restarting all five rounds, a third attempt with no
measurable benefit expected. The last two puzzles use the frozen run 2 creator.

With more time, in this order: have the reviewer try to solve each clue without seeing the answer, which would likely have caught RANCH; record access by the clue's own story;
learn a few solve rates instead of ten effects; and compare creators over dozens of days.

## Appendix: the two runs as measured

Added during the submission audit, copied by script from the two improvement logs.

| Run | Round | News date | Sports | Entertainment | Current affairs | Distance from target | Loss, policy in use | Loss, untrained |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 2026-12-26 | 5 (gave up) | 2 (gave up) | 5 | 1.0 | 0.525 | 0.525 |
| 1 | 2 | 2026-12-27 | 5 | 6 | 6 | 0.0 | 0.559 | 0.484 |
| 1 | 3 | 2026-12-28 | 6 | 4 (gave up) | 6 | 0.33 | 0.351 | 0.389 |
| 1 | 4 | 2026-12-29 | 5 | 7 | 6 | 0.33 | 0.462 | 0.439 |
| 1 | 5 | 2026-12-30 | 3 (gave up) | 5 | 5 | 0.67 | 0.624 | 0.578 |
| 2 | 1 | 2026-12-21 | 6 | 6 | 4 | 0.33 | 0.377 | 0.377 |
| 2 | 2 | 2026-12-22 | 5 (gave up) | 5 | 6 | 0.0 | 0.412 | 0.416 |
| 2 | 3 | 2026-12-23 | 5 | 5 | 4 | 0.33 | 0.435 | 0.445 |
| 2 | 4 | 2026-12-24 | 7 | 7 | 4 | 1.0 | 0.408 | 0.435 |
| 2 | 5 | 2026-12-25 | 5 | 6 | 6 | 0.0 | 0.546 | 0.561 |
