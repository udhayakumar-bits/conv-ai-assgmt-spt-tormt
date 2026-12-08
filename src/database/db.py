"""SQLite connection, initialization and sample seed data."""
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "tournament.db"
SCHEMA = Path(__file__).with_name("schema.sql")
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con
def initialize_database(seed=True):
    with get_connection() as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        if seed:
            con.executemany("INSERT OR IGNORE INTO teams(team_name) VALUES (?)",
                            [("Team A",),("Team B",),("Team C",),("Team D",)])
            con.executemany("INSERT OR IGNORE INTO grounds(ground_name,location) VALUES (?,?)",
                            [("Ground 1","Community Sports Complex"),("Ground 2","Community Sports Complex")])
if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized at {DB_PATH}")
