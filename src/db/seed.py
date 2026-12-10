"""Create the SQLite file from schema.sql and load teams and pitches.

Run again to reset to a clean state:  python -m src.db.seed
"""
from src.db.repo import DB_PATH, initialize_database


def reset_database(db_path=None):
    path = db_path or DB_PATH
    if path.exists():
        path.unlink()
    initialize_database(seed=True, db_path=path)


if __name__ == "__main__":
    reset_database()
    print(f"Database initialized at {DB_PATH}")
