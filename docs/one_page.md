# One page: a crossword engine that learns

*Results so far: five training rounds and final-1. To be updated after final-2 and final-3.*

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

**What the creator learned.** After round 1, where the entertainment fan solved only 2, it moved from standard to direct clues and from
5 to 6 headline words. Over five rounds it lowered its general estimate of the player, and came to rate the
entertainment fan as weaker and the current affairs fan as stronger. Words a persona had not seen anywhere were solved 3 times in 26.

**Did it improve?** Not measurably. Mean distance from the 5 to 6 target went 1.0, 0.0, 0.33, 0.33, 0.67. That looks better than round 1, but
the trained model predicted the player no better than the untrained one. On December 31 both were 1.0 from
target. Replaying one unchanged puzzle gave the entertainment fan 2, 5, 7 and 3, so chance alone covers the
differences between rounds. The starting beliefs were also close to right, which left little to learn. In simulation the same
learning rule does help when the starting beliefs are wrong.

**Where the player is unlike a person.** It recalls every article exactly and never skims. It knows far more than
a real fan. It gives up by a counter, not from boredom. It shares a model with the creator, so the clues may suit it
better than they suit people. And it judges only solvability, so nothing in the loop rewards a clue for being fun.
