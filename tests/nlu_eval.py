"""Intent and entity accuracy of the NLU layer on labelled utterances.

Run:  python tests/nlu_eval.py
Compares the rules with the LLM; the LLM column needs the local model
(MODEL_FILE downloaded with python -m src.llm.download).
"""
import csv
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.llm import client
from src.nlu.extract import extract_detailed

DATA = Path(__file__).with_name("data") / "nlu_utterances.csv"


def load_cases(path=DATA):
    """(utterance, expected intent, expected entities) rows from the CSV."""
    with open(path, newline="", encoding="utf-8") as f:
        return [(r["text"], r["intent"], json.loads(r["entities"]))
                for r in csv.DictReader(f)]


def evaluate(mode, cases=None):
    """Run every case in the given NLU mode; return accuracy counts."""
    cases = cases if cases is not None else load_cases()
    previous = os.environ.get("NLU_MODE")
    os.environ["NLU_MODE"] = mode

    intent_ok = entity_ok = entity_total = llm_answers = 0
    misses = []

    try:
        for text, intent, entities in cases:
            got_intent, got_entities, source = extract_detailed(text)
            llm_answers += source == "llm"
            intent_ok += got_intent == intent

            for key, value in entities.items():
                entity_total += 1
                entity_ok += got_entities.get(key) == value

            if got_intent != intent:
                misses.append(f"{text!r} -> {got_intent} (expected {intent})")
    finally:
        if previous is None:
            os.environ.pop("NLU_MODE", None)
        else:
            os.environ["NLU_MODE"] = previous

    return {"mode": mode, "cases": len(cases), "intent_ok": intent_ok,
            "entity_ok": entity_ok, "entity_total": entity_total,
            "llm_answers": llm_answers, "misses": misses}


def report(result):
    print(f"[{result['mode']}] intent {result['intent_ok']}/{result['cases']}"
          f", entities {result['entity_ok']}/{result['entity_total']}")

    if result["mode"] == "llm":
        print(f"[llm] answered by the LLM: {result['llm_answers']}/"
              f"{result['cases']} (the rest fell back to rules)")

    for miss in result["misses"]:
        print(f"  INTENT MISS: {miss}")


def main():
    report(evaluate("rules"))

    if client.is_available():
        report(evaluate("llm"))
    else:
        print("[llm] skipped: local model not available (see README, Download the model)")


if __name__ == "__main__":
    main()
