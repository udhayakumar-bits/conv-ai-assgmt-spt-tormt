
import importlib
import sqlite3
from contextlib import contextmanager


def _get_connection():
    """Load the team's existing SQLite connection function."""
    possible_modules = (
        "src.database.db",
        "src.database",
        "src.db",
        "db",
    )

    for module_name in possible_modules:
        try:
            module = importlib.import_module(module_name)
            if hasattr(module, "get_connection"):
                return module.get_connection()
        except ImportError:
            continue

    raise ImportError(
        "Could not find get_connection(). Check the location of your db.py file."
    )


@contextmanager
def _database_connection(connection=None):
    """Use a supplied connection or open the team's database connection."""
    con = connection if connection is not None else _get_connection()
    try:
        yield con
    finally:
        if connection is None:
            con.close()


def _result(status, message, data=None):
    return {"status": status, "message": message, "data": data}


def record_score(match_id, team_a_score, team_b_score, connection=None):
    """
    Record a match score.

    Scores must be non-negative integers.
    A match with an existing score or a disputed/cancelled status
    cannot receive another score.
    """
    if isinstance(team_a_score, bool) or not isinstance(team_a_score, int):
        return _result("error", "Team A score must be an integer.")

    if isinstance(team_b_score, bool) or not isinstance(team_b_score, int):
        return _result("error", "Team B score must be an integer.")

    if team_a_score < 0 or team_b_score < 0:
        return _result("error", "Scores cannot be negative.")

    try:
        with _database_connection(connection) as con:
            with con:
                match = con.execute(
                    "SELECT match_id, status FROM matches WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if match is None:
                    return _result("error", "Match not found.")

                if match["status"] in ("DISPUTED", "CANCELLED", "FINALIZED"):
                    return _result(
                        "error",
                        f"Cannot record a score for a {match['status']} match."
                    )

                existing = con.execute(
                    "SELECT score_id FROM scores WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if existing:
                    return _result(
                        "error",
                        "A score has already been recorded for this match."
                    )

                cursor = con.execute(
                    """
                    INSERT INTO scores
                        (match_id, team_a_score, team_b_score)
                    VALUES (?, ?, ?)
                    """,
                    (match_id, team_a_score, team_b_score)
                )

                con.execute(
                    "UPDATE matches SET status = 'COMPLETED' WHERE match_id = ?",
                    (match_id,)
                )

                score = con.execute(
                    """
                    SELECT score_id, match_id, team_a_score,
                           team_b_score, recorded_at
                    FROM scores
                    WHERE score_id = ?
                    """,
                    (cursor.lastrowid,)
                ).fetchone()

                return _result("success", "Score recorded successfully.", dict(score))

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")


def get_score(match_id, connection=None):
    """Retrieve the score for a particular match."""
    try:
        with _database_connection(connection) as con:
            score = con.execute(
                """
                SELECT score_id, match_id, team_a_score,
                       team_b_score, recorded_at
                FROM scores
                WHERE match_id = ?
                """,
                (match_id,)
            ).fetchone()

            if score is None:
                return _result("error", "No score found for this match.")

            return _result("success", "Score retrieved successfully.", dict(score))

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")


def finalize_score(match_id, connection=None):
    """
    Finalize a completed match.

    Finalization is blocked while an OPEN or UNDER_REVIEW dispute exists.
    """
    try:
        with _database_connection(connection) as con:
            with con:
                match = con.execute(
                    "SELECT status FROM matches WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if match is None:
                    return _result("error", "Match not found.")

                if match["status"] != "COMPLETED":
                    return _result(
                        "error",
                        "Only completed matches can be finalized."
                    )

                pending = con.execute(
                    """
                    SELECT dispute_id
                    FROM disputes
                    WHERE match_id = ?
                      AND status IN ('OPEN', 'UNDER_REVIEW')
                    """,
                    (match_id,)
                ).fetchone()

                if pending:
                    return _result(
                        "error",
                        "Cannot finalize a match with an unresolved dispute."
                    )

                con.execute(
                    "UPDATE matches SET status = 'FINALIZED' WHERE match_id = ?",
                    (match_id,)
                )

                return _result(
                    "success",
                    "Match score finalized successfully.",
                    {"match_id": match_id, "status": "FINALIZED"}
                )

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")
        
