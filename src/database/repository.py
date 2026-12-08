"""Shared read-only database helpers."""
from src.database.db import get_connection
def get_teams():
    with get_connection() as con:
        return [dict(r) for r in con.execute("SELECT * FROM teams ORDER BY team_id")]
def get_grounds():
    with get_connection() as con:
        return [dict(r) for r in con.execute("SELECT * FROM grounds ORDER BY ground_id")]
