import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import repo
from src.llm import client


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    """Every test gets a fresh seeded database."""
    path = tmp_path / "test.db"
    monkeypatch.setattr(repo, "DB_PATH", path)
    repo.initialize_database(db_path=path)
    return path


@pytest.fixture(autouse=True)
def offline_nlu(monkeypatch):
    """Tests use the rules unless they opt in to NLU_MODE=llm with a mock."""
    monkeypatch.setenv("NLU_MODE", "rules")
    monkeypatch.setenv("RESPONSE_MODE", "template")
    monkeypatch.delenv("MODEL_FILE", raising=False)
    monkeypatch.setattr(client, "_model", None)
    monkeypatch.setattr(client, "_load_error", None)
