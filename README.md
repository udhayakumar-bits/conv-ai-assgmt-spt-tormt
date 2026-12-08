# Group 70 – Community Sports Tournament Scheduling and Dispute Coordinator

**Course:** BITS Pilani WILP – Conversational AI (S1-26_AIMLCZG521)  
**Assignment:** Assignment 1 – Phase I  
**Group:** 70

## 1. Project Overview

The Community Sports Tournament Scheduling and Dispute Coordinator is a conversational application intended to help community tournament organizers manage fixtures, team and ground availability, match scores, score disputes, and tournament standings.

Users interact through a Streamlit chat interface. The conversational layer interprets requests, collects missing details, and prepares structured requests for the application backend.

**Core principle:** The chatbot must not claim that an operation succeeded merely because it understood the request. The backend must validate business rules and persist successful changes before the chatbot reports success.

## 2. Problem Statement

Tournament organizers coordinate teams, grounds, match time slots, score submissions, and disputes. Manual coordination can lead to double-booked teams or grounds, inconsistent score records, and standings being calculated using disputed results.

This project aims to provide a conversational interface backed by deterministic application logic and persistent storage.

## 3. Phase I Functional Scope

The agreed target capabilities are:

1. View the tournament schedule.
2. Schedule a match between two registered teams.
3. Check team availability.
4. Check ground availability.
5. Detect and prevent scheduling conflicts.
6. Record match scores.
7. Raise a score dispute for a match.
8. Track dispute status.
9. Resolve a dispute.
10. View tournament standings.
11. Prevent unresolved disputed matches from contributing to finalized standings.
12. Maintain context across multiple conversation turns.

**Status note:** These are the target Phase I capabilities. Not all are implemented or integrated yet. See Section 8.

## 4. Technology Stack

- Python
- Streamlit
- SQLite
- Pytest
- Current conversational prototype: Python regular expressions and keyword-based intent/entity extraction

The current chatbot is rule-based. Do not describe it as LLM-powered unless an LLM/NLP component is subsequently implemented and integrated.

## 5. High-Level Architecture

```text
              Tournament Organizer
                       |
                       v
                Streamlit Chat UI
                       |
                       v
               Chatbot Orchestrator
                       |
          +------------+------------+
          |            |            |
          v            v            v
        Intent      Entity      Conversation
      Recognition  Extraction     State
          |            |            |
          +------------+------------+
                       |
                       v
              Required-field check
                       |
             +---------+---------+
             |                   |
       Missing fields       Complete request
             |                   |
             v                   v
       Clarification       Structured backend
          prompt               request
                                  |
                                  v
                         Application backend
                          /       |       \
                         v        v        v
                    Scheduling Tournament Database
                      module     module    layer
                         \        |       /
                          \       v      /
                           Backend result
                                  |
                                  v
                         Chatbot response
                                  |
                                  v
                                 User
```

The chatbot handles language and dialogue. Backend modules handle business-rule validation, database operations, and authoritative outcomes.

## 6. Repository Structure

The current starter repository is organized as follows. Some backend modules are still placeholders and must be completed by their owners.

```text
.
├── app.py
├── requirements.txt
├── README.md
├── data/
│   └── .gitkeep
├── src/
│   ├── __init__.py
│   ├── common/
│   │   ├── __init__.py
│   │   └── contracts.py
│   ├── chatbot/
│   │   ├── __init__.py
│   │   ├── intent_handler.py
│   │   ├── entity_extraction.py
│   │   ├── conversation_state.py
│   │   ├── response_generator.py
│   │   └── orchestrator.py
│   ├── database/
│   │   ├── __init__.py
│   │   ├── schema.sql
│   │   ├── db.py
│   │   └── repository.py
│   ├── scheduling/
│   │   ├── __init__.py
│   │   ├── schedule_manager.py
│   │   ├── availability_checker.py
│   │   └── conflict_detector.py
│   ├── tournament/
│   │   ├── __init__.py
│   │   ├── score_manager.py
│   │   ├── dispute_manager.py
│   │   └── standings.py
│   └── dashboard/
│       └── __init__.py
└── tests/
    └── test_chatbot.py
```

## 7. Setup and Run Instructions

### 7.1 Prerequisites

- Python installed
- Git installed
- VS Code (recommended)

### 7.2 Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd <REPOSITORY_FOLDER>
```

Replace the placeholders with the team's actual GitHub URL and repository folder.

### 7.3 Create and activate a virtual environment (recommended)

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the environment's Python executable directly or follow your organization's approved PowerShell policy. Do not change machine-wide security settings just for this project.

### 7.4 Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 7.5 Initialize the SQLite database

```powershell
python -m src.database.db
```

This runs the current database initialization code. Schema and seed data may evolve as the database module is completed.

### 7.6 Run the Streamlit application

```powershell
python -m streamlit run app.py
```

Open the local address printed in the terminal, typically `http://localhost:8501`.

### 7.7 Run tests

Run all tests:

```powershell
python -m pytest -v
```

Run chatbot tests only:

```powershell
python -m pytest tests/test_chatbot.py -v
```

## 8. Current Implementation Status

### 8.1 Conversational AI / Dialogue module – prototype implemented

The current chatbot work includes:

- Intent recognition using keyword/regular-expression patterns.
- Entity extraction for supported fields such as team names, ground, date, time, match ID, and score.
- Conversation state storing current intent, collected entities, missing fields, and conversation history.
- Required-field detection and clarification prompts.
- An orchestrator connecting intent recognition, entity extraction, state management, and clarification logic.
- Streamlit chat integration.
- Structured backend request preparation once required fields are present.
- A helper to format backend success, conflict, not-found, clarification, and error outcomes.
- Six initial automated tests.

Example multi-turn flow tested:

```text
User: Schedule a match between Team A and Team B
Bot:  What date should I use?

User: Tomorrow
Bot:  What time should the match start?

User: 10 AM
Bot:  Which ground should I book?

User: Ground 1
Bot:  I have all the required information. Let me check the details before proceeding.
```

This proves information collection only. It does **not** prove that a match was actually scheduled.

### 8.2 Test results recorded

Command:

```powershell
python -m pytest tests/test_chatbot.py -v
```

Recorded result:

```text
6 passed, 1 warning
```

The warning came from a compatibility notice in an installed anyio/pytest plugin. It did not cause a test failure.

The six tests cover:
1. Schedule intent recognition.
2. Entity extraction for a sample scheduling request.
3. Missing-field detection.
4. Multi-turn scheduling conversation.
5. Formatting a backend success response.
6. Formatting a backend conflict response.

These are initial chatbot module tests, not full end-to-end application tests.

### 8.3 Not yet complete or integrated

- Actual scheduling validation and match creation.
- Team and ground availability checks using stored data.
- Conflict detection and prevention.
- Score recording and retrieval.
- Dispute creation, tracking, and resolution.
- Standings calculation and exclusion of unresolved disputed matches.
- Complete integration across chatbot, scheduling, tournament, and database modules.
- End-to-end and negative/edge-case testing.
- Final evaluation evidence and assignment documentation.

## 9. Team Responsibilities and Remaining Work

The following is the working division used in the recent repository implementation. **Confirm that the member numbers match the team's final allocation before treating this as the official contribution record.** The assignment execution plan previously circulated may show a different member-to-role mapping; reconcile that mapping with the team before finalizing this section.

### Member 1 – Conversational AI / Dialogue Management

**Implemented so far:**

- Rule-based intent recognition.
- Regex-based entity extraction.
- Multi-turn conversation state.
- Missing-information detection and clarification prompts.
- Chatbot orchestrator.
- Streamlit chat integration.
- Structured backend request preparation.
- Backend response formatting helper.
- Six initial automated tests.

**Remaining improvements:**

- Expand intent/entity coverage for all agreed use cases.
- Handle ambiguous requests, corrections, and invalid values.
- Normalize dates and times into a consistent backend format.
- Integrate with actual backend functions once their interfaces are finalized.
- Report success only after receiving confirmed backend success.
- Add LLM/NLP integration if required by the final design and assignment expectations.

### Member 2 – Scheduling and Conflict Detection

**Files owned:**

```text
src/scheduling/
├── schedule_manager.py
├── availability_checker.py
└── conflict_detector.py
```

**Work to complete:**

- Create and retrieve match fixtures.
- Validate that both teams exist and are different.
- Validate that the selected ground exists.
- Check whether either team has another match during the requested time slot.
- Check whether the ground is already booked during the requested time slot.
- Detect overlapping matches and prevent conflicting bookings.
- Return a structured result to the caller.
- Add tests for valid schedules, team conflicts, ground conflicts, invalid teams/grounds, and boundary cases.

### Member 3 – Scores, Disputes, and Standings

**Files owned:**

```text
src/tournament/
├── score_manager.py
├── dispute_manager.py
└── standings.py
```

**Work to complete:**

- Record and retrieve match scores.
- Validate score submissions against existing matches.
- Create score disputes linked to matches.
- Track dispute status.
- Resolve disputes and preserve the final outcome.
- Calculate standings using the agreed tournament rules.
- Exclude matches with unresolved score disputes from finalized standings.
- Add tests for score validation, dispute lifecycle, and standings calculations.

### Member 4 – Database, Streamlit UI, and Integration

**Files owned:**

```text
src/database/
├── schema.sql
├── db.py
└── repository.py

src/dashboard/
└── interface.py

app.py
```

**Work to complete:**

- Finalize SQLite tables and relationships for teams, grounds, matches, scores, and disputes.
- Implement reusable database connection and repository functions.
- Add representative seed data for local testing.
- Connect scheduling and tournament modules to database operations.
- Integrate the modules into the application flow.
- Improve the Streamlit interface to show schedules, scores, disputes, standings, and action outcomes.
- Handle database and application errors gracefully.
- Coordinate end-to-end integration tests with all members.

### Shared responsibilities – all members

- Agree on and maintain shared request/response contracts.
- Use feature branches and pull requests, or the team's agreed Git workflow.
- Pull and test the latest shared changes before integration.
- Add tests for each owned module.
- Review the integrated application and fix defects.
- Keep individual contributions traceable through commits and the contribution record.
- Prepare and demonstrate each member's own technical contribution.

## 10. Shared Backend Communication Contract

The current shared contract file is:

```text
src/common/contracts.py
```

Intended request shape:

```python
{
    "intent": "SCHEDULE_MATCH",
    "entities": {
        "team_a": "Team A",
        "team_b": "Team B",
        "date": "tomorrow",
        "start_time": "10 AM",
        "ground": "Ground 1"
    }
}
```

Intended response shape:

```python
{
    "status": "success",
    "message": "Match scheduled successfully.",
    "data": {
        "match_id": 101
    }
}
```

Statuses currently handled by the chatbot response formatter:

- `success`
- `conflict`
- `not_found`
- `needs_clarification`
- `error`

**Integration note:** These are prototype conventions. Before final integration, all members must agree on exact field names, normalized date/time formats, error semantics, and whether backend functions return dictionaries or typed objects. The current `TypedDict` definitions are type hints; they do not validate data at runtime.

## 11. Business Rules to Confirm and Enforce

The backend—not the chatbot—must enforce tournament rules.

Proposed rules for team confirmation:

1. Both teams must be registered.
2. A team cannot play itself.
3. The ground must be registered.
4. A team cannot have overlapping matches.
5. A ground cannot host overlapping matches.
6. Scores can only be recorded for an existing match.
7. Disputes must refer to an existing match.
8. A dispute must have a defined status and resolution process.
9. Unresolved disputed matches must not contribute to finalized standings.

The team must explicitly agree on match duration, scheduling buffer, points for win/draw/loss, tie-breakers, and how standings are updated after a dispute is resolved. Do not assume these values without team approval.

## 12. Development Workflow

Recommended workflow:

1. Pull the latest shared branch.
2. Create or switch to the agreed feature branch.
3. Work in the files owned by your module unless a shared change is agreed.
4. Run relevant tests locally.
5. Commit with a clear message.
6. Push the branch and open a pull request, or follow the team's agreed review process.
7. Review integration with other module owners.
8. Run the complete test suite after merging.

Before a final demonstration:

```powershell
python -m pytest -v
python -m streamlit run app.py
```

## 13. Known Limitations of the Current Prototype

- Intent recognition and entity extraction are rule-based, not LLM-based.
- Regex extraction supports only implemented patterns; varied natural-language phrasing may not be recognized.
- Relative dates such as "tomorrow" are currently retained as text. Reliable scheduling requires conversion to a normalized date using an agreed timezone.
- The orchestrator prepares a backend request but does not execute scheduling or other backend operations.
- The response formatter exists, but actual backend responses are not yet wired into the Streamlit conversation flow.
- The six passing tests cover the chatbot prototype only; they do not establish that the full tournament application works end to end.
- Scheduling, tournament, and database functionality must be completed and tested before the application can be described as fully functional.

## 14. Phase II – Possible Extensions

The project topic identifies these possible extensions:

- Schedule optimization.
- Rules retrieval.
- Automated standings.
- Dispute evidence handling.
- Notifications.

These are extensions beyond the current Phase I prototype and should be considered after the core Phase I workflow is stable.

## 15. Final Project Readiness Checklist

- [ ] Confirm project title, target users, problem statement, initial use cases, architecture, and Phase II extension with faculty.
- [ ] Confirm all four member roles and contribution ownership.
- [ ] Finalize shared request/response contracts.
- [ ] Complete scheduling and conflict-detection logic.
- [ ] Complete score, dispute, and standings logic.
- [ ] Complete database schema, repository functions, and seed data.
- [ ] Integrate all modules into the Streamlit application.
- [ ] Add at least five functional scenario tests and at least two negative/edge tests, including multi-turn context and graceful recovery.
- [ ] Run and record end-to-end test evidence.
- [ ] Complete the report, contribution record, and AI assistance disclosure as required.
- [ ] Record each member's individual demonstration and final submission evidence.
- [ ] Tag the final repository version for submission.

---

**Current project status:** Conversational AI prototype implemented and six chatbot tests passing. Full backend integration and the remaining tournament capabilities are still in progress.
