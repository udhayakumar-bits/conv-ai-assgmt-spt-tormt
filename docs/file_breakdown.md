**Table 1 — File-level breakdown of the repository**

Items marked *Planned* are in the design but not yet in the code.

**src/app.py** (1 Presentation)
* Responsibility: Streamlit chat page: sidebar role selector (administrator, captain, spectator), the Day 1 start date caption, chat history and a "Start New Conversation" button. It creates the database on first run, passes the text to the dialogue manager and shows the reply. The conversation state is held in the Streamlit session state.
* Key contents: module-level script (no `main()`), `process_message()`, `ConversationState`

**src/nlu/preprocess.py** (2-A Pre-processing)
* Responsibility: Normalises the text, parses dates and times, and converts "Day X", "tomorrow" or a calendar date to a tournament day number from the start date (FR-03). It also returns the slot as (day, "HH:MM"). *Planned:* fuzzy matching of team and pitch names against the reference lists (FR-02). For now `rules.py` matches known names exactly (case-insensitive).
* Key contents: `normalize_text()`, `normalize_date()`, `normalize_time()`, `to_day_number()`, `normalize_slot()`

**src/llm/client.py** (2-B Local model) — new
* Responsibility: Loads the quantised GGUF model (Qwen2.5-7B-Instruct, Q4_K_M) once with `llama-cpp-python` and exposes `chat_json()` (output constrained to a JSON schema) and `chat_text()`. Decoding is greedy (temperature 0) with a fixed seed. Settings come from `MODEL_REPO`, `MODEL_FILE`, `N_CTX`, `N_THREADS` and `N_GPU_LAYERS`. The model loads on the first call, so that call is slower. A failed load is remembered (no retry on every message) and every call raises `LLMUnavailable`, which makes the callers use the rules and templates. Generation is serialised with a lock.
* Key contents: `chat_json()`, `chat_text()`, `is_available()`, `model_path()`, `LLMUnavailable`, `SEED`

**src/llm/download.py** (2-B Local model) — new
* Responsibility: One-time download of the GGUF weights from Hugging Face into `models/` (git-ignored). Run with `python -m src.llm.download`. Split models (`-00001-of-0000N.gguf`) are fetched in full.
* Key contents: `main()`, `files_to_fetch()`

**src/nlu/extract.py** (2-B Intent and entities)
* Responsibility: NLU entry point: `extract()` returns `(intent, entities)` and `extract_detailed()` also returns the source (`llm` or `rules`). `NLU_MODE=rules` (the default) uses `rules.py`. `NLU_MODE=llm` sends the text, the current intent and `last_entities` to the local model through `llm/client.py`, with the output constrained to a JSON schema (intents, team and pitch names as enums, integer IDs and scores), so it always parses. `validate_call()` then checks the intent, argument names, types and known team and pitch names, and returns the same shape as `rules.py`. It falls back to `rules.py` when the model cannot be loaded, the intent is UNKNOWN, or validation fails. A local model gives no confidence score, so "low confidence" means one of these cases. Tool results are never sent to the model.
* Key contents: `extract()`, `extract_detailed()`, `build_schema()`, `call_llm()`, `validate_call()`, `SYSTEM_INSTRUCTION`, `LLMError`

**src/nlu/rules.py** (2-B Rule fallback)
* Responsibility: Regex and keyword patterns for eight intents covering the six use cases: list team matches, check pitch availability, schedule, reschedule, record score, raise dispute, resolve dispute, view standings. It also extracts entities: team names, pitch, day, start time, match ID and score. Works offline and is the baseline for the NLU evaluation (O2).
* Key contents: `INTENT_PATTERNS`, `identify_intent()`, `extract_entities()`

**src/dialogue/state.py** (2-C Dialogue state)
* Responsibility: `ConversationState` holds the current intent, entities, missing entities, conversation history, role, the pending action and `last_entities` (the references of the last finished request, such as the match ID). The pending action is kept in memory for now.
* Key contents: `ConversationState`, `update_intent()`, `update_entities()`, `add_message()`, `remember()`, `clear_request()`, `reset()`

**src/dialogue/manager.py** (2-C Dialogue manager)
* Responsibility: Merges new entities with the state, asks for the first missing slot, fills team slots from a lone team mention, and finds the match from "team + day" when no match ID is given. It interprets yes/no for a pending write action, runs read actions straight away, routes the request to the tool layer and words every reply through `generate_reply()` (executed actions) or `generate_prompt()` (questions, confirmations, cancellations, unknown messages), with the fixed text as fallback. It resolves "that match" or "it" from `last_entities` and passes `last_entities` to the NLU. *Planned:* selecting by 1-2-3 from a list of alternatives.
* Key contents: `process_message()` (reports `reply_source`), `get_missing_entities()`, `generate_clarification()`, `REQUIRED_ENTITIES`, `CLARIFICATION_QUESTIONS`, `WRITE_INTENTS`, `_resolve_match_id()`, `_resolve_reference()`, `_remember()`, `_run_tool()`

**src/response/generate.py** (2-E Response generator) — new
* Responsibility: `generate_reply()` returns `(reply, source)`. With `RESPONSE_MODE=llm` it makes a second, short plain-text generation with the local model, placing the user message, the intent and the `ToolResult` in the prompt as data, and shows the reply only if the guard passes. It uses the template reply from `formatter.py` when `RESPONSE_MODE=template` (the default), the model cannot be loaded, or the guard rejects the reply. The model never reads or writes data. Each message costs up to two generations (NLU and reply). It also words the non-tool replies the same way through `generate_prompt()`: clarifying questions, confirmation prompts and reminders, cancellations, and the reply to a message it did not understand (including greetings). Each has a fixed fallback text.
* Key contents: `generate_reply()`, `generate_prompt()`, `call_llm_reply()`, `call_llm_prompt()`, `PROMPT_INSTRUCTIONS`, `SYSTEM_INSTRUCTION`, `ReplyError`

**src/response/guard.py** (2-E Reply guard) — new
* Responsibility: `check_reply()` compares an LLM reply with the `ToolResult` it was written from and returns the problems found (empty means it passes). It checks that the status wording matches (a failed result is never described as done, a success never as a failure, a pending result asks for confirmation, a simulated one says nothing changed), that every number, day, time, ID and score appears in the result, that every team and pitch named is in the result, and that every alternative is offered exactly as given. `check_prompt()` applies the same rules to the other replies: no claim that an action happened, no invented numbers, teams or pitches, a clarification must ask a question, a cancellation must say nothing changed, and a confirmation must repeat every detail of the action and ask for "yes". The check is deliberately strict, so it can reject a reply that is correct but worded unusually; the template is then used.
* Key contents: `check_reply()`, `check_prompt()`, `SUCCESS_CLAIM`, `FAILURE_CLAIM`

**src/response/formatter.py** (2-E Template fallback)
* Responsibility: Builds the deterministic reply from a `ToolResult`. The wording and icon are chosen from the result status, so the reply never claims success for an action that did not happen (FR-19). It formats match lists, pitch availability, the standings table (with provisional points) and conflicts with alternatives. It is the fallback for `generate.py`.
* Key contents: `format_result()`, `STATUS_ICONS`

**src/tools/types.py** (3 Shared types)
* Responsibility: Shared return types used by the tools, the dialogue manager and the formatter (Section 3.2). Roles are plain strings; the allowed roles are defined in `validator.py`.
* Key contents: `Status`, `ToolResult` (with `success()`, `failed()`, `ok`), `BackendRequest`. 

**src/tools/validator.py** (3-D Validator)
* Responsibility: Pure rule checks that never write to the database: role permission, Day 1–60, registered and distinct teams, valid slot time, maintenance on a pitch day, and team and pitch time conflicts. It also holds the tournament settings (`START_DATE`, `SLOT_HOURS`, `TOTAL_DAYS`) and the time helpers. Alternatives are currently generated in `scheduling.py`.
* Key contents: `validate_match_request()`, `validate_day()`, `validate_slot()`, `check_role()`, `has_time_conflict()`, `find_conflicts()`, `check_team_availability()`, `check_pitch_availability()`, `is_under_maintenance()`, `slot_bounds()`

**src/tools/scheduling.py** (3 Read and write tools)
* Responsibility: Team match and pitch availability queries (UC1, UC2) and the schedule and reschedule actions (UC3, UC4). Writes validate and commit the change and its audit row in one transaction. On a conflict they return up to three valid alternatives (other pitch, later slot, later day).
* Key contents: `get_schedule()`, `pitch_availability()`, `schedule_match()`, `reschedule_match()`, `_find_alternatives()`

**src/tools/results.py** (3 Read and write tools)
* Responsibility: Score recording, disputes and standings (UC5, UC6). Administrators and captains can record scores and raise disputes; only administrators can resolve them. Standings use win 2, draw 1, loss 0 with net run difference as the tie-break, and points from disputed matches are shown as provisional. Every write adds an audit row.
* Key contents: `record_score()`, `get_score()`, `finalize_score()`, `raise_dispute()`, `find_open_dispute()`, `update_dispute_status()`, `resolve_dispute()`, `calculate_standings()`

**src/db/schema.sql** (4 Data)
* Responsibility: SQLite tables `teams`, `pitches`, `matches`, `maintenance_blocks`, `disputes`, `audit_log` and `pending_actions`, with their constraints (Figure 3). Scores are stored on `matches`. `audit_log` is append-only, enforced by triggers.
* Key contents: CREATE TABLE statements, CHECK constraints (day 1–60, status values), audit triggers

**src/db/seed.py** (4 Data)
* Responsibility: Resets the database and loads the synthetic dataset: seven teams and five pitches (the lists are defined in `repo.py`). Run with `python -m src.db.seed`. *Planned:* start date 2026-12-10 set from here, the example matches and the Delhi maintenance block used in the scenarios. For now the start date comes from `START_DATE` in the environment.
* Key contents: `reset_database()`, `__main__` block. *Planned:* `seed()`

**src/db/repo.py** (4 Data)
* Responsibility: Database connection (the path can be overridden with `TOURNAMENT_DB`), a `database_connection()` context manager that opens or reuses a connection, schema initialisation and seed lists, query helpers, and the append-only audit writer. Tools commit or roll back with `with con:`. `write_audit()` is owned by Member 3. *Planned:* a `transaction()` context manager that commits or rolls back.
* Key contents: `get_connection()`, `database_connection()`, `initialize_database()`, `get_teams()`, `get_pitches()`, `get_matches()`, `get_maintenance_blocks()`, `write_audit()`, `TEAMS`, `PITCHES`

**tests/conftest.py** (Tests) — new
* Responsibility: Gives every test a fresh, seeded temporary database by pointing `DB_PATH` at a temp file. It also forces `NLU_MODE=rules` and `RESPONSE_MODE=template` without a local model unless a test opts in to the LLM with a mock.
* Key contents: `db` and `offline_nlu` fixtures (autouse)

**tests/test_validator.py** (Tests)
* Responsibility: Unit tests for time overlap and buffer rules, team and pitch conflicts, cancelled matches, the day range, slot validity, role permissions and maintenance blocks. Also scheduling, rescheduling (including a conflict leaving the match unchanged), the audit entry, the 1–3 alternatives on a conflict, and the UC1 and UC2 queries (O1). *Planned:* checking that every alternative is itself valid.
* Key contents: `test_team_conflict()`, `test_pitch_conflict()`, `test_day_must_be_within_1_to_60()`, `test_role_permissions()`, `test_pitch_scheduling_conflict_offers_up_to_three_alternatives()`, `test_reschedule_match()`

**tests/test_standings.py** (Tests)
* Responsibility: Standings and results checks: 2/1/0 points, net-difference tie-break, provisional points for disputed matches, resolving a dispute, administrator-only resolution, and rejecting a second or negative score (O4).
* Key contents: `test_win_2_draw_1_loss_0()`, `test_tie_break_is_net_score_difference()`, `test_disputed_points_are_provisional()`, `test_only_administrator_resolves_disputes()`

**tests/test_dialogues.py** (Tests)
* Responsibility: Intent and entity tests for each use case, date and slot normalisation, multi-turn slot filling followed by confirmation, cancel with "no", a conflict reply that never claims success, spectator write blocking, and a check that reply wording matches the `ToolResult` status (O3, O5). *Planned:* the failure-injection hook and scripted dialogue runner (`run_script()`).
* Key contents: `chat()` helper, `test_multi_turn_slot_filling_then_confirmation()`, `test_write_needs_explicit_yes_and_can_be_cancelled()`, `test_conflict_reply_never_claims_success()`, `test_formatter_matches_status()`

**tests/test_extract_llm.py** (Tests) — new
* Responsibility: LLM extraction with the local model mocked, so no weights are needed. Checks that a valid answer is used, that scores are folded into a score dict, that context and the JSON schema are sent, and that an unavailable model, an UNKNOWN intent, bad argument types, an unknown team and an unexpected argument all fall back to the rules. Also checks that `NLU_MODE=rules` never calls the model and that "that match" resolves from `last_entities`.
* Key contents: `fake_llm()`, `test_valid_llm_call_is_used()`, `test_bad_llm_output_falls_back_to_rules()`, `test_that_match_uses_last_entities()`

**tests/test_guard.py** (Tests) — new
* Responsibility: What the reply guard accepts and rejects: status wording, invented numbers, scores, teams and pitches, missing or altered alternatives, and for prompts (clarify, confirm, cancel, unknown) no success claims, a question for a clarification, and a confirmation that repeats every detail and asks for "yes" (O3).
* Key contents: `test_guard_accepts_faithful_failure_reply()`, `test_guard_requires_every_alternative_unchanged()`, `test_prompt_guard_confirmation_must_repeat_every_detail()`

**tests/test_reply_generation.py** (Tests) — new
* Responsibility: LLM reply and prompt generation with the model call mocked. Checks that a guarded reply is used, that a rejected reply, an error or an unavailable model falls back to the template, that `RESPONSE_MODE=template` never calls the model, and the dialogue's use of natural prompts for clarifications, confirmations, cancellations and unknown messages.
* Key contents: `test_guard_failure_uses_template()`, `test_unavailable_model_uses_template()`, `test_dialogue_uses_natural_prompts_for_clarify_confirm_cancel()`

**tests/test_llm_client.py** (Tests) — new
* Responsibility: The local client with `llama-cpp` replaced by a fake: greedy decoding with a fixed seed, the schema is passed through, unusable JSON is rejected, a missing `MODEL_FILE` or missing weights is reported, a failed load is remembered, and split models download every shard.
* Key contents: `test_decoding_is_greedy_with_a_fixed_seed()`, `test_failed_load_is_remembered_not_retried()`, `test_sharded_models_download_every_part()`

**tests/nlu_eval.py, tests/data/** (Tests)
* Responsibility: `nlu_eval.py` measures intent and entity accuracy on the labelled utterances in `tests/data/nlu_utterances.csv`, for the rules and, when the local model is available, for the LLM (O2). It also reports how many LLM runs fell back to the rules. *Planned:* the dialogue scripts (`scripts/*.yaml`).
* Key contents: `load_cases()`, `evaluate()`, `report()`, `nlu_utterances.csv`. *Planned:* `scripts/*.yaml`

**README.md, CONTRIBUTIONS.md, STREAM_LINK.txt** (Project)
* Responsibility: Purpose, architecture, prerequisites, setup, run commands, tests, limitations and team ownership; per-member evidence; the Stream link. All members contribute to `CONTRIBUTIONS.md`. Today `CONTRIBUTIONS.md` is a template with blank member rows and `STREAM_LINK.txt` is a placeholder.
* Key contents: —

**requirements.txt, .env.example** (Project)
* Responsibility: Dependencies (`streamlit`, `llama-cpp-python`, `huggingface-hub`, `python-dotenv`, `pytest`) with minimum versions only. *Planned:* pinning exact versions. `.env.example` holds placeholders for `MODEL_REPO`, `MODEL_FILE`, `N_CTX`, `N_THREADS`, `N_GPU_LAYERS`, `NLU_MODE`, `RESPONSE_MODE`, `START_DATE` and `SLOT_HOURS`. No secrets are committed and the model weights in `models/` are git-ignored.
* Key contents: —

**evidence/, docs/, report/** (Project)
* Responsibility: Screenshots, logs and transcripts; diagram sources for Figures 1–3; the final report PDF. All members add their own evidence. `evidence/` has empty `screenshots/`, `logs/` and `transcripts/` folders and `report/` is empty for now; `docs/` holds this file.
* Key contents: —
