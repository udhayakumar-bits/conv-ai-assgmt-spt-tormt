"""SQLite connection, initialization and all SQL access."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.getenv("TOURNAMENT_DB", ROOT / "data" / "tournament.db"))
SCHEMA = Path(__file__).with_name("schema.sql")

TEAMS = [
    "Vision Indians", "Audio Risers", "NLP Super Agents", "Data Capitals",
    "Math Titans", "Ops Royals", "Python Challengers",
]
PITCHES = ["Mumbai", "Hyderabad", "Delhi", "Chennai", "Bangalore"]


def get_connection(db_path=None):
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


@contextmanager
def database_connection(connection=None):
    """Use a supplied connection, or open and close one."""
    con = connection if connection is not None else get_connection()
    try:
        yield con
    finally:
        if connection is None:
            con.close()


def initialize_database(seed=True, db_path=None):
    with get_connection(db_path) as con:
        con.executescript(SCHEMA.read_text(encoding="utf-8"))
        if seed:
            con.executemany("INSERT OR IGNORE INTO teams(team_name) VALUES (?)",
                            [(t,) for t in TEAMS])
            con.executemany("INSERT OR IGNORE INTO pitches(pitch_name) VALUES (?)",
                            [(p,) for p in PITCHES])


def get_teams(con=None):
    return _rows("SELECT * FROM teams ORDER BY team_id", con)


def get_pitches(con=None):
    return _rows("SELECT * FROM pitches ORDER BY pitch_id", con)


def get_matches(con=None):
    """All matches with team and pitch names resolved."""
    return _rows(
        """
        SELECT m.match_id, m.match_day, m.slot_start, m.status,
               m.team_a_score, m.team_b_score,
               ta.team_name AS team_a, tb.team_name AS team_b,
               p.pitch_name AS pitch
        FROM matches m
        JOIN teams ta ON ta.team_id = m.team_a_id
        JOIN teams tb ON tb.team_id = m.team_b_id
        JOIN pitches p ON p.pitch_id = m.pitch_id
        ORDER BY m.match_day, m.slot_start, m.match_id
        """, con)


def get_maintenance_blocks(con=None):
    return _rows(
        """
        SELECT b.block_id, b.match_day, b.reason, p.pitch_name AS pitch
        FROM maintenance_blocks b JOIN pitches p ON p.pitch_id = b.pitch_id
        """, con)


def write_audit(con, actor_role, action, entity=None, entity_id=None, details=None):
    """Append one audit entry on the caller's connection (same transaction)."""
    con.execute(
        "INSERT INTO audit_log(actor_role, action, entity, entity_id, details) "
        "VALUES (?,?,?,?,?)",
        (actor_role, action, entity, entity_id, details))


def _rows(sql, con=None):
    if con is not None:
        return [dict(r) for r in con.execute(sql)]
    with get_connection() as own:
        return [dict(r) for r in own.execute(sql)]
