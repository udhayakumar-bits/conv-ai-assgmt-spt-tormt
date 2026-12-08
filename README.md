# Group 70 – Community Sports Tournament Scheduling and Dispute Coordinator

Phase I starter project. Python + Streamlit + SQLite + Pytest.

## Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m src.database.db
streamlit run app.py
```

## Ownership
- Member 1: Conversational AI / dialogue management
- Member 2: Scheduling / availability / conflict detection
- Member 3: Scores / disputes / standings
- Member 4: Database / UI / integration

The chatbot interprets language; Python backend and database validate operations. Never report success unless the backend confirms it.

This scaffold includes Member 1's baseline modules, initial database schema and seed data, placeholder interfaces for Members 2 and 3, a minimal Streamlit shell, and tests. Confirm match duration, buffer time, points rules and dispute workflow with the team before finalizing.
