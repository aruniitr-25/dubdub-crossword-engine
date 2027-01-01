# Requirement audit

Status is **Done** only where the evidence has been run. **Waiting** means the code is tested offline but the real-news run has not happened yet.

| Requirement | Where | Evidence | Status |
|---|---|---|---|
| 9×9 grid, exactly 8 connected words | `creator/grid_builder.py` | `test_fifty_random_layouts_are_valid`, `test_validator_catches_damage` | Done |
| Crossword numbering and coordinates | `grid_builder.number` | `test_numbering_shares_a_number...`, original checker | Done |
| Independent validation | `creator/validator.py` | `test_validator_catches_disconnected_words` and others | Done |
| Every answer and clue from that day's news | `candidate_extraction.check`, `validator.grounding_errors` | `test_ungrounded_entries_are_rejected`, `test_created_puzzle_is_valid_and_grounded` | Done offline |
| Strict publication date, no substitution | `news/acquisition.py` | `test_edition_drops_wrong_dates...`, `test_missing_news_is_an_error...` | Done |
| Swappable news source | `news/providers.py` | Guardian and RSS parsers tested on mocked responses | Waiting for a live Guardian call |
| Three personas, right articles, 3/4/6 miss limits | `player/personas.py`, `player/referee.py` | `test_miss_limits`, `test_each_persona_reads_only_its_category` | Done |
| Empty guess is a miss, correct guess resets | `referee.play_persona` | `test_blanks_and_skipped_clues...`, `test_correct_guess_resets...` | Done |
| Player has no memory and never changes | Separate process, `fingerprint` | `test_real_processes_play...`, `test_fingerprint_changes_with_the_player` | Done |
| Player never sees answers | `PlayerView`, masked grid | `test_view_cannot_carry_answers_or_sources`, `test_only_solved_letters_are_revealed` | Done |
| Creator updates itself from play | `learning/` | `test_opposite_feedback_gives_opposite_plans`, `test_five_rounds_each_using...` | Done offline |
| Five rounds, five days, one command | `scripts/train.py` | `tests/test_pipeline.py` | Waiting for the real run |
| Improvement log written by code | `evaluation/reports.py` | `outputs/improvement_log.json` | Waiting for the real run |
| Three unseen days, policy frozen | `scripts/generate_final.py` | `test_final_run_does_not_learn`, `test_refuses_training_days...` | Waiting for the real run |
| Output matches the sample exactly | `schemas.Puzzle` | `test_output_has_exactly_the_sample_fields`, `test_all_eight_puzzles_pass...` | Done offline |
| Original checker unmodified | `check_puzzle.py` | Byte-identical to the supplied file | Done |
| Provider-independent LLM, keys in `.env` | `llm/` | `test_provider_requests`, `test_missing_api_key_is_explained` | Waiting for a live Gemini call |
| Failure handling | throughout | Missing news, bad JSON, retries, empty candidates, impossible grid, crash and resume | Done |
| One-page explanation | `docs/one_page.md` | Needs the real results | Waiting |
