# Requirement audit

Status is **Done** only where the evidence has been run. **Waiting** means the evidence does not exist yet.

| Requirement | Where | Evidence | Status |
|---|---|---|---|
| 9×9 grid, exactly 8 connected words | `creator/grid_builder.py` | `test_fifty_random_layouts_are_valid`, `test_validator_catches_damage` | Done |
| Crossword numbering and coordinates | `grid_builder.number` | `test_numbering_shares_a_number...`, original checker | Done |
| Independent validation | `creator/validator.py` | `test_validator_catches_disconnected_words` and others | Done |
| Every answer and clue from that day's news | `candidate_extraction.check`, `validator.grounding_errors` | `test_ungrounded_entries_are_rejected`, `test_created_puzzle_is_valid_and_grounded` | Done: code checks on all real puzzles; clue wording is uneven |
| Strict publication date, no substitution | `news/acquisition.py`, `news/providers.py` (first publication date too, added after training; see README limitations) | `test_edition_drops_wrong_dates...`, `test_missing_news_is_an_error...` | Done |
| Swappable news source | `news/providers.py` | Live Guardian calls for 7 days; RSS tested on mocked responses only | Done |
| Three personas, right articles, 3/4/6 miss limits | `player/personas.py`, `player/referee.py` | `test_miss_limits`, `test_each_persona_reads_only_its_category` | Done |
| Empty guess is a miss, correct guess resets | `referee.play_persona` | `test_blanks_and_skipped_clues...`, `test_correct_guess_resets...` | Done |
| Player has no memory and never changes | Separate process, `fingerprint` | `test_real_processes_play...`, `test_fingerprint_changes_with_the_player` | Done |
| Player never sees answers | `PlayerView`, masked grid | `test_view_cannot_carry_answers_or_sources`, `test_only_solved_letters_are_revealed` | Done |
| Creator updates itself from play | `learning/` | `test_opposite_feedback_gives_opposite_plans`, `test_five_rounds_each_using...`, `outputs/creator_state.json` (v0 to v5) | Done; no measurable improvement in either of two runs, explained in `docs/learning_investigation.md` |
| Five rounds, five days, one command | `scripts/train.py` | `outputs/training/run.log` and `runs/run-1/training/run.log`, both uninterrupted | Done |
| Improvement log written by code | `evaluation/reports.py` | `outputs/improvement_log.json` | Done |
| Three unseen days, policy frozen | `scripts/generate_final.py` | `test_final_run_does_not_learn`, `test_refuses_training_days...`, `outputs/final/` | final-1 done; final-2 and final-3 wait for Jan 1 and 2 to end (UTC) |
| Output matches the sample exactly | `schemas.Puzzle` | `test_output_has_exactly_the_sample_fields`, `test_all_eight_puzzles_pass...`, `scripts/validate_outputs.py` on all real puzzles | Done |
| Original checker unmodified | `check_puzzle.py` | Byte-identical to the supplied file | Done |
| Provider-independent LLM, keys in `.env` | `llm/` | `test_provider_requests`, `test_missing_api_key_is_explained`, live Gemini run | Done |
| Failure handling | throughout | Missing news, bad JSON, retries, empty candidates, impossible grid, crash and resume | Done |
| One-page explanation | `docs/one_page.md` | Written from the real results | Update after final-3 |
