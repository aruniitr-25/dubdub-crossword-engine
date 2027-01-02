# One page: a crossword engine that learns

*Results so far: two training runs, final-1 and final-2. To be updated after final-3.*

**Key choices.** The LLM does only the language work: it reads the day's Guardian articles, proposes answers with a quoted
source sentence, and writes clues at three levels. Code does everything that can be checked. It confirms the answer and
quote are in the article, searches about 1,200 valid grids, and validates the result separately. The player is a separate
process per persona. It gets a masked grid, clues, headlines and its own category's articles, and has no field through
which an answer could reach it. Both agents use Gemini 3.5 Flash-Lite, chosen to fit free limits.

The creator learns with a small Bayesian model of the chance that each persona solves a word. It looks at whether
they read the article, whether the answer is in a headline, clue level, familiarity, length and crossings. After each round it
refits on every attempt so far, then changes its plan for the next puzzle and how it scores grids.

**Rejected.** Reinforcement learning, because five rounds are far too few. Letting the LLM rewrite its own prompt, because the
effect cannot be measured. LLM-drawn grids, because they are unreliable. LangGraph, because the flow is one fixed loop.

**What the creator learned.** In both runs it moved from standard to direct clues after round 1, and to more headline words. In run 2 it
also learned that being in a headline matters more than it assumed; run 1 did not show that. Words a persona had seen nowhere in the clue's own story were solved only 10 times in 71.

**Did it improve?** Not measurably. In run 1, chance hid any effect: one unchanged puzzle gave the entertainment fan 2, 5, 7 and 3. So I made
the player take a majority of three replies, tightened the clue rules, froze both and ran five rounds again on other days. Mean distance from
target in run 2 was 0.33, 0.0, 0.33, 1.0, 0.0. The trained model predicted the player slightly better than the untrained one, but within
the margin of error. On December 31 the trained creator scored 3, 3, 5 and the untrained one 6, 6, 6,
mostly because of two misleading clues. On January 1 it was 5, 5, 7 against 6, 6, 4. Given the same candidate words, training changed the puzzles about as much as a new random seed. The
starting beliefs were already close to right, and five rounds are too few to refine them.

**Where the player is unlike a person.** It recalls every article exactly and never skims. It knows far more than
a real fan. It gives up by a counter, not from boredom. It shares a model with the creator, so the clues may suit it
better than they suit people. And it judges only solvability, so nothing in the loop rewards a clue for being fun.
