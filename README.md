# BITS-PL Tournament Scheduling and Dispute Coordinator

A conversational assistant for a community sports tournament. It lets an administrator, a team captain or a spectator schedule matches, check pitch availability, record scores, raise and resolve disputes, and view standings, all through a chat interface.

Built for **Conversational AI (S1-26_AIMLCZG521), Assignment 1, Phase I, Group 70**, BITS Pilani WILP. The same repository carries on into Phase II. The Phase I submission is the git tag `assignment-1`.

> All data is synthetic. No real login is used; roles are simulated from the sidebar.

---

## 1. What it does

| ID | Use case | Example request |
|----|----------|-----------------|
| UC1 | List a team's matches | "Show me all matches for Math Titans" |
| UC2 | Pitches available on a given day | "Which pitches are free on Day 12?" |
| UC3 | Schedule a match (conflict check, up to 3 alternatives) | "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi" |
| UC4 | Reschedule a match | "Move the Vision Indians match on Day 8 to Day 9" |
| UC5 | Record a score, raise or resolve a dispute | "Record 3-1 for match 14" / "Raise a dispute on match 14" |
| UC6 | Standings (disputed points shown as provisional) | "Show the table" |

**Tournament set-up (synthetic)**

- 7 teams: Vision Indians, Audio Risers, NLP Super Agents, Data Capitals, Math Titans, Ops Royals, Python Challengers.
- 5 pitches: Mumbai, Hyderabad, Delhi, Chennai, Bangalore.
- Must finish within 60 days. Day 1 is `START_DATE`, so Day 60 is `START_DATE + 59 days`.
- All times are IST. A slot is 2 hours including changeover.
- Points: win 2, draw 1, loss 0. Scores are runs, and the Phase I tie-break is net runs (not shown) only.
- Roles: administrator, team captain, spectator.

**Behavioural guarantees**

- Every write action is summarised, needs an explicit "yes", runs in one database transaction, and writes an audit entry.
- Every tool result carries one status: `SUCCESS`, `FAILED`, `PENDING_CONFIRMATION` or `SIMULATED`. The reply text always matches that status, so the bot never claims success for something that did not happen.

---

## 2. Architecture

The LLM does two jobs: it **extracts intent and entities** (schema-constrained JSON) and it **words the reply** from a tool result. It never reads or writes data. All facts and all writes come from deterministic Python tools. The tool result is passed to the model as prompt data, and a **reply guard** checks the generated reply (status wording and every date, time, ID, team, pitch, score and alternative) against the tool result. If the check fails, the model call fails, or `RESPONSE_MODE=template`, a deterministic template reply is used instead.

```
Streamlit UI  ->  nlu (preprocess, extract, rules)
              ->  dialogue (manager, state)
              ->  tools (validator, scheduling, results)  ->  db (SQLite)
              ->  response/formatter  ->  reply
```

Imports flow in one direction: `app -> nlu / dialogue -> tools -> db`. The `tools` package never imports `nlu`, `dialogue` or `response`.

| Layer | Responsibility |
|-------|----------------|
| UI (`app.py`) | Chat window, sidebar role and date controls |
| NLU | Normalise text, run the local model for intent and entities, or fall back to rules |
| Dialogue | Track multi-turn state, slot filling, confirmation of pending actions |
| Tools | Validate, schedule, record results and compute standings; return a `ToolResult` |
| DB | SQLite schema, seed data, repository functions |
| Response | Turn a `ToolResult` into the user-facing reply |

**Tech stack**

- Python 3.12
- Streamlit (chat UI)
- SQLite via `sqlite3`
- LLM: **Qwen2.5-7B-Instruct** (Hugging Face, open weights), 4-bit GGUF (Q4_K_M) from `Qwen/Qwen2.5-7B-Instruct-GGUF`, run locally with `llama-cpp-python`
- Decoding: greedy (temperature 0, fixed seed); extraction output is constrained to a JSON schema
- Rule-based fallback and template replies need no model (`NLU_MODE=rules`, `RESPONSE_MODE=template`)

The model runs on your own machine. After the one-time weight download there is no network use and no API key.

---

## 3. Repository layout

```
.
├── src/
│   ├── app.py                  # Streamlit entry point
│   ├── nlu/
│   │   ├── preprocess.py       # text normalisation
│   │   ├── extract.py          # local-model extraction (schema-constrained JSON)
│   │   └── rules.py            # rule-based fallback
│   ├── dialogue/
│   │   ├── manager.py          # turn handling, confirmation flow
│   │   └── state.py            # conversation state
│   ├── tools/
│   │   ├── types.py            # ToolResult and status enum
│   │   ├── validator.py        # rules, conflicts, day-range checks
│   │   ├── scheduling.py       # UC1-UC4
│   │   └── results.py          # UC5-UC6, disputes, standings
│   ├── llm/
│   │   ├── client.py           # loads the model once; chat_json(), chat_text()
│   │   └── download.py         # one-time download of the GGUF weights
│   ├── db/
│   │   ├── schema.sql
│   │   ├── seed.py             # teams, pitches, initial data
│   │   └── repo.py             # all SQL access
│   └── response/
│       ├── generate.py         # LLM writes the reply from a ToolResult
│       ├── guard.py            # checks reply wording and facts against the ToolResult
│       └── formatter.py        # template fallback: ToolResult -> reply text
├── tests/
│   ├── test_validator.py
│   ├── test_standings.py
│   ├── test_dialogues.py       # scenario and multi-turn tests
│   ├── test_guard.py           # reply guard accepts/rejects
│   ├── nlu_eval.py             # intent/entity accuracy check
│   └── data/
├── evidence/                   # screenshots/, logs/, transcripts/
├── docs/                       # architecture diagrams
├── report/                     # Group_70_A1_PhaseI_Report.pdf
├── README.md
├── CONTRIBUTIONS.md
├── STREAM_LINK.txt
├── requirements.txt
└── .env.example
```

**Database tables:** `teams`, `pitches`, `matches`, `maintenance_blocks`, `disputes`, `audit_log` (append-only), `pending_actions`.

---

## 4. Getting started

### Prerequisites

- Python 3.11
- About 5 GB of free disk and enough RAM for a 7B 4-bit model
- Network access once, to download the weights from Hugging Face (not needed if you run with `NLU_MODE=rules RESPONSE_MODE=template`)

### Install

```bash
git clone <REPO_URL>
cd bitspl-coordinator

python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env
```

| Variable | Purpose | Example |
|----------|---------|---------|
| `MODEL_REPO` | Hugging Face repo holding the GGUF file | `Qwen/Qwen2.5-7B-Instruct-GGUF` |
| `MODEL_FILE` | Q4_K_M GGUF file name from that repo | `[file name]` |
| `N_CTX` | Context window | `4096` |
| `N_THREADS` | CPU threads | `[n]` |
| `N_GPU_LAYERS` | Layers offloaded to GPU (0 = CPU only) | `0` |
| `NLU_MODE` | `llm` uses the local model, `rules` uses the offline fallback | `llm` |
| `RESPONSE_MODE` | `llm` lets the local model word replies (guarded), `template` uses fixed templates only | `llm` |
| `START_DATE` | Calendar date of Day 1 (YYYY-MM-DD) | `2026-12-10` |
| `SLOT_HOURS` | Match slot length including changeover | `2` |

Never commit `.env`. Only `.env.example` is tracked.

### Download the model (one time)

```bash
python -m src.llm.download
```

This fetches the Q4_K_M GGUF file from Hugging Face into the local model folder.

### Initialise the database

```bash
python -m src.db.seed
```

This creates the SQLite file from `schema.sql` and loads the 7 teams and 5 pitches. Run it again to reset to a clean state.

### Run

```bash
streamlit run src/app.py
```

Open the URL Streamlit prints (usually http://localhost:8501). Pick a role in the sidebar, then start chatting.

To run without the model:

```bash
NLU_MODE=rules RESPONSE_MODE=template streamlit run src/app.py
```

---

## 5. Testing

```bash
pytest tests/
```

| Group | IDs | What it covers |
|-------|-----|----------------|
| Scenario tests | T1-T6 | One per use case (S1-S6 map to UC1-UC6), including the multi-turn flow |
| Negative tests | N1-N8 | Invalid input and rule violations, such as double-booking, a day outside 1-60, an unknown team, a missing confirmation, and a disallowed role |
| Multi-turn tests | M1-M2 | Slot filling and confirmation across several turns |

Intent and entity accuracy for the NLU layer can be measured with:

```bash
python tests/nlu_eval.py
```

Test results and screenshots used in the report are kept in `evidence/`.

---

## 6. Notes on the LLM

- Extraction uses JSON-schema constrained decoding, so the output always parses; the code then validates slot values against the team and pitch lists.
- Decoding is greedy (temperature 0) with a fixed seed, so the same prompt gives the same output on the same machine and build.
- Reply generation is a second, short plain-text generation; the ToolResult is placed in the prompt as data. Each message therefore costs up to two generations, which is the main latency cost on a local model. The first request after start-up is slower while the model loads.
- The guard rejects any reply whose wording or facts do not match the ToolResult, and the template reply is used instead.
- The rule-based fallback and template replies keep the app working if the model cannot be loaded.
- Model, quantisation and decoding settings are recorded in the report's reproducibility table; pin the GGUF file name and checksum there.

---

## 7. Scope

**Phase I (this tag):** UC1 to UC6, role simulation, audit log, honest action status, scenario, negative and multi-turn tests.

**Deferred to Phase II:** team availability and rest days, maintenance-block creation tool, remaining-fixtures feasibility report, score correction, multi-admin concurrency, head-to-head tie-break, pitch-manager role, real authentication, schedule optimisation, rulebook retrieval (RAG), dispute evidence handling, automated standings and notifications.

---

## 8. Team and deliverables

**Group 70**

| Member | Reg. no. | Module |
|--------|----------|--------|
| [Name 1] | [Reg no.] | NLU and dialogue |
| [Name 2] | [Reg no.] | Database, validator, scheduling |
| [Name 3] | [Reg no.] | Results, disputes, standings, audit writer |
| [Name 4] | [Reg no.] | UI, formatter, tests, README and evidence |

Detailed contributions are in `CONTRIBUTIONS.md`.

**Phase I deliverables**

- Technical report: `Group_70_A1_PhaseI_Report.pdf`
- Source code: this repository, tag `assignment-1`
- Demo video (12-20 minutes, all four members present their own module): see `STREAM_LINK.txt`