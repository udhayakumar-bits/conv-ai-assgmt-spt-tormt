"""Intent and entity accuracy of the NLU layer on labelled utterances.

Run:  python tests/nlu_eval.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.nlu.extract import extract

# (utterance, expected intent, expected entities that must be present)
CASES = [
    ("Show me all matches for Math Titans", "LIST_TEAM_MATCHES",
     {"team": "Math Titans"}),
    ("Which pitches are free on Day 12?", "CHECK_PITCH_AVAILABILITY",
     {"day": "Day 12"}),
    ("Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi",
     "SCHEDULE_MATCH",
     {"team_a": "Data Capitals", "team_b": "Ops Royals", "day": "Day 5",
      "start_time": "10:00", "pitch": "Delhi"}),
    ("Move the Vision Indians match on Day 8 to Day 9", "RESCHEDULE_MATCH",
     {"team": "Vision Indians", "day": "Day 8", "new_day": "Day 9"}),
    ("Record 3-1 for match 14", "RECORD_SCORE", {"match_id": 14}),
    ("Raise a dispute on match 14", "RAISE_DISPUTE", {"match_id": 14}),
    ("Resolve the dispute on match 14", "RESOLVE_DISPUTE", {"match_id": 14}),
    ("Show the table", "VIEW_STANDINGS", {}),
    ("What is the weather like?", "UNKNOWN", {}),
]


def main():
    intent_ok = entity_ok = entity_total = 0

    for text, intent, entities in CASES:
        got_intent, got_entities = extract(text)
        intent_ok += got_intent == intent

        for key, value in entities.items():
            entity_total += 1
            entity_ok += got_entities.get(key) == value

        if got_intent != intent:
            print(f"INTENT MISS: {text!r} -> {got_intent} (expected {intent})")

    print(f"Intent accuracy: {intent_ok}/{len(CASES)}")
    print(f"Entity accuracy: {entity_ok}/{entity_total}")


if __name__ == "__main__":
    main()
