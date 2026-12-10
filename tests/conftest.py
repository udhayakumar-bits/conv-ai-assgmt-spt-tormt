import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import repo


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    """Every test gets a fresh seeded database."""
    path = tmp_path / "test.db"
    monkeypatch.setattr(repo, "DB_PATH", path)
    repo.initialize_database(db_path=path)
    return path
