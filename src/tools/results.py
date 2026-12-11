"""UC5-UC6: scores, disputes and standings."""

import sqlite3

from src.db import repo
from src.tools import validator
from src.tools.types import ToolResult

WIN_POINTS = 2
DRAW_POINTS = 1


def _refresh_match_status(con, match_id):
    """Restore the match status after no active disputes remain."""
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
        new_status = "DISPUTED"
    else:
        score = con.execute(
            "SELECT team_a_score FROM matches WHERE match_id = ?",
            (match_id,)
        ).fetchone()

        new_status = (
            "COMPLETED" if score["team_a_score"] is not None else "SCHEDULED"
        )

    con.execute(
        "UPDATE matches SET status = ? WHERE match_id = ?",
        (new_status, match_id)
    )


# --------------------------------
# Scores
# --------------------------------

def record_score(
    match_id, team_a_score, team_b_score,
    actor_role="administrator", connection=None
) -> ToolResult:
    """
    Record a match score.

    Scores must be non-negative integers.
    A match with an existing score or a disputed/cancelled status
    cannot receive another score.
    """
    denied = validator.check_role(actor_role, "record_score")
    if denied:
        return denied

    if isinstance(team_a_score, bool) or not isinstance(team_a_score, int):
        return ToolResult.failed("Team A score must be an integer.")

    if isinstance(team_b_score, bool) or not isinstance(team_b_score, int):
        return ToolResult.failed("Team B score must be an integer.")

    if team_a_score < 0 or team_b_score < 0:
        return ToolResult.failed("Scores cannot be negative.")

    try:
        with repo.database_connection(connection) as con:
            with con:
                match = con.execute(
                    """
                    SELECT match_id, status, team_a_score
                    FROM matches WHERE match_id = ?
                    """,
                    (match_id,)
                ).fetchone()

                if match is None:
                    return ToolResult.failed("Match not found.")

                if match["status"] in ("DISPUTED", "CANCELLED", "FINALIZED"):
                    return ToolResult.failed(
                        f"Cannot record a score for a {match['status']} match."
                    )

                if match["team_a_score"] is not None:
                    return ToolResult.failed(
                        "A score has already been recorded for this match."
                    )

                con.execute(
                    """
                    UPDATE matches
                    SET team_a_score = ?, team_b_score = ?,
                        status = 'COMPLETED'
                    WHERE match_id = ?
                    """,
                    (team_a_score, team_b_score, match_id)
                )

                repo.write_audit(
                    con, actor_role, "RECORD_SCORE", "match", match_id,
                    f"{team_a_score}-{team_b_score}"
                )

                return ToolResult.success(
                    "Score recorded successfully.",
                    {"match_id": match_id, "team_a_score": team_a_score,
                     "team_b_score": team_b_score}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def get_score(match_id, connection=None) -> ToolResult:
    """Retrieve the score for a particular match."""
    try:
        with repo.database_connection(connection) as con:
            match = con.execute(
                """
                SELECT match_id, team_a_score, team_b_score
                FROM matches WHERE match_id = ?
                """,
                (match_id,)
            ).fetchone()

            if match is None or match["team_a_score"] is None:
                return ToolResult.failed("No score found for this match.")

            return ToolResult.success(
                "Score retrieved successfully.", dict(match)
            )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def finalize_score(
    match_id, actor_role="administrator", connection=None
) -> ToolResult:
    """
    Finalize a completed match.

    Finalization is blocked while an OPEN or UNDER_REVIEW dispute exists.
    """
    denied = validator.check_role(actor_role, "resolve_dispute")
    if denied:
        return denied

    try:
        with repo.database_connection(connection) as con:
            with con:
                match = con.execute(
                    "SELECT status FROM matches WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if match is None:
                    return ToolResult.failed("Match not found.")

                if match["status"] != "COMPLETED":
                    return ToolResult.failed(
                        "Only completed matches can be finalized."
                    )

                con.execute(
                    "UPDATE matches SET status = 'FINALIZED' "
                    "WHERE match_id = ?",
                    (match_id,)
                )

                repo.write_audit(
                    con, actor_role, "FINALIZE_SCORE", "match", match_id
                )

                return ToolResult.success(
                    "Match score finalized successfully.",
                    {"match_id": match_id, "status": "FINALIZED"}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


# --------------------------------
# Disputes
# --------------------------------

def raise_dispute(
    match_id, raised_by, description,
    actor_role="administrator", connection=None
) -> ToolResult:
    """Raise a dispute about a tournament match."""
    denied = validator.check_role(actor_role, "raise_dispute")
    if denied:
        return denied

    if not isinstance(raised_by, str) or not raised_by.strip():
        return ToolResult.failed(
            "The name of the person raising the dispute is required."
        )

    if not isinstance(description, str) or not description.strip():
        return ToolResult.failed("Please provide a dispute description.")

    try:
        with repo.database_connection(connection) as con:
            with con:
                match = con.execute(
                    "SELECT match_id, status FROM matches WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if match is None:
                    return ToolResult.failed("Match not found.")

                if match["status"] in ("CANCELLED", "FINALIZED"):
                    return ToolResult.failed(
                        "A dispute cannot be raised for a cancelled "
                        "or finalized match."
                    )

                cursor = con.execute(
                    """
                    INSERT INTO disputes (match_id, raised_by, description)
                    VALUES (?, ?, ?)
                    """,
                    (match_id, raised_by.strip(), description.strip())
                )

                con.execute(
                    "UPDATE matches SET status = 'DISPUTED' "
                    "WHERE match_id = ?",
                    (match_id,)
                )

                repo.write_audit(
                    con, actor_role, "RAISE_DISPUTE", "dispute",
                    cursor.lastrowid, description.strip()
                )

                dispute = con.execute(
                    """
                    SELECT dispute_id, match_id, raised_by, description,
                           status, resolution, created_at, resolved_at
                    FROM disputes
                    WHERE dispute_id = ?
                    """,
                    (cursor.lastrowid,)
                ).fetchone()

                return ToolResult.success(
                    "Dispute raised successfully.", dict(dispute)
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def list_disputes(connection=None) -> ToolResult:
    """Every dispute, newest first."""
    try:
        with repo.database_connection(connection) as con:
            disputes = [dict(row) for row in con.execute(
                """
                SELECT dispute_id, match_id, raised_by, description, status,
                       resolution
                FROM disputes
                ORDER BY dispute_id DESC
                """
            )]

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")

    return ToolResult.success(
        f"Found {len(disputes)} "
        f"{'dispute' if len(disputes) == 1 else 'disputes'}.",
        {"disputes": disputes, "count": len(disputes)}
    )


def find_open_dispute(match_id, connection=None) -> ToolResult:
    """Look up the active dispute for a match (used when resolving by match)."""
    try:
        with repo.database_connection(connection) as con:
            dispute = con.execute(
                """
                SELECT dispute_id, match_id, status
                FROM disputes
                WHERE match_id = ? AND status IN ('OPEN', 'UNDER_REVIEW')
                ORDER BY dispute_id DESC
                """,
                (match_id,)
            ).fetchone()

            if dispute is None:
                return ToolResult.failed(
                    "There is no open dispute for this match."
                )

            return ToolResult.success("Dispute found.", dict(dispute))

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def update_dispute_status(
    dispute_id, new_status, actor_role="administrator", connection=None
) -> ToolResult:
    """
    Move an OPEN dispute to UNDER_REVIEW or REJECTED.

    RESOLVED disputes must be handled through resolve_dispute().
    """
    denied = validator.check_role(actor_role, "resolve_dispute")
    if denied:
        return denied

    allowed_statuses = {"UNDER_REVIEW", "REJECTED"}

    if new_status not in allowed_statuses:
        return ToolResult.failed("Status must be UNDER_REVIEW or REJECTED.")

    try:
        with repo.database_connection(connection) as con:
            with con:
                dispute = con.execute(
                    """
                    SELECT dispute_id, match_id, status
                    FROM disputes
                    WHERE dispute_id = ?
                    """,
                    (dispute_id,)
                ).fetchone()

                if dispute is None:
                    return ToolResult.failed("Dispute not found.")

                if dispute["status"] not in ("OPEN", "UNDER_REVIEW"):
                    return ToolResult.failed("This dispute is already closed.")

                con.execute(
                    "UPDATE disputes SET status = ? WHERE dispute_id = ?",
                    (new_status, dispute_id)
                )

                if new_status == "REJECTED":
                    con.execute(
                        """
                        UPDATE disputes
                        SET resolved_at = CURRENT_TIMESTAMP
                        WHERE dispute_id = ?
                        """,
                        (dispute_id,)
                    )
                    _refresh_match_status(con, dispute["match_id"])

                repo.write_audit(
                    con, actor_role, "UPDATE_DISPUTE", "dispute",
                    dispute_id, new_status
                )

                return ToolResult.success(
                    f"Dispute status changed to {new_status}.",
                    {"dispute_id": dispute_id, "status": new_status}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def resolve_dispute(
    dispute_id, resolution, actor_role="administrator", connection=None
) -> ToolResult:
    """Resolve a dispute. Only the administrator role may do this."""
    denied = validator.check_role(actor_role, "resolve_dispute")
    if denied:
        return ToolResult.failed(
            "Administrator authorization is required to resolve disputes."
        )

    if not isinstance(resolution, str) or not resolution.strip():
        return ToolResult.failed("Please provide the dispute resolution.")

    try:
        with repo.database_connection(connection) as con:
            with con:
                dispute = con.execute(
                    """
                    SELECT dispute_id, match_id, status
                    FROM disputes
                    WHERE dispute_id = ?
                    """,
                    (dispute_id,)
                ).fetchone()

                if dispute is None:
                    return ToolResult.failed("Dispute not found.")

                if dispute["status"] not in ("OPEN", "UNDER_REVIEW"):
                    return ToolResult.failed(
                        "This dispute has already been closed."
                    )

                con.execute(
                    """
                    UPDATE disputes
                    SET status = 'RESOLVED',
                        resolution = ?,
                        resolved_at = CURRENT_TIMESTAMP
                    WHERE dispute_id = ?
                    """,
                    (resolution.strip(), dispute_id)
                )

                _refresh_match_status(con, dispute["match_id"])

                repo.write_audit(
                    con, actor_role, "RESOLVE_DISPUTE", "dispute",
                    dispute_id, resolution.strip()
                )

                return ToolResult.success(
                    "Dispute resolved successfully.",
                    {"dispute_id": dispute_id, "status": "RESOLVED",
                     "resolution": resolution.strip()}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


# --------------------------------
# Standings
# --------------------------------

def calculate_standings(connection=None) -> ToolResult:
    """
    Calculate standings for all teams.

    Points: win 2, draw 1, loss 0.
    Tie-break: net run difference only, then team name for a stable order.
    Matches with a recorded score count, including DISPUTED ones; points
    from disputed matches are reported as provisional_points.
    Teams with no scored matches are included with zero statistics.
    """
    try:
        with repo.database_connection(connection) as con:

            standings = {}

            for team in con.execute(
                "SELECT team_id, team_name FROM teams ORDER BY team_name"
            ):
                standings[team["team_id"]] = {
                    "team_id": team["team_id"],
                    "team_name": team["team_name"],
                    "played": 0,
                    "won": 0,
                    "drawn": 0,
                    "lost": 0,
                    "points": 0,
                    "provisional_points": 0
                }

            matches = con.execute(
                """
                SELECT team_a_id, team_b_id, team_a_score, team_b_score,
                       status
                FROM matches
                WHERE team_a_score IS NOT NULL
                  AND status IN ('COMPLETED', 'FINALIZED', 'DISPUTED')
                """
            ).fetchall()

            # Net runs, used only for the tie-break and not reported.
            net_runs = dict.fromkeys(standings, 0)

            for match in matches:
                team_a = standings[match["team_a_id"]]
                team_b = standings[match["team_b_id"]]

                score_a = match["team_a_score"]
                score_b = match["team_b_score"]
                provisional = match["status"] == "DISPUTED"

                team_a["played"] += 1
                team_b["played"] += 1

                net_runs[match["team_a_id"]] += score_a - score_b
                net_runs[match["team_b_id"]] += score_b - score_a

                if score_a > score_b:
                    team_a["won"] += 1
                    team_b["lost"] += 1
                    earned = ((team_a, WIN_POINTS), (team_b, 0))

                elif score_b > score_a:
                    team_b["won"] += 1
                    team_a["lost"] += 1
                    earned = ((team_a, 0), (team_b, WIN_POINTS))

                else:
                    team_a["drawn"] += 1
                    team_b["drawn"] += 1
                    earned = ((team_a, DRAW_POINTS), (team_b, DRAW_POINTS))

                for team, points in earned:
                    team["points"] += points
                    if provisional:
                        team["provisional_points"] += points

            ordered_standings = sorted(
                standings.values(),
                key=lambda team: (
                    -team["points"],
                    -net_runs[team["team_id"]],
                    team["team_name"].lower()
                )
            )

            for position, team in enumerate(ordered_standings, start=1):
                team["position"] = position

            return ToolResult.success(
                "Tournament standings calculated successfully.",
                ordered_standings
            )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")
