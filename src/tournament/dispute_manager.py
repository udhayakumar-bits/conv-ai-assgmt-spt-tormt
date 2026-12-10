
import sqlite3
from contextlib import contextmanager

# Defining internal helper functions directly to avoid ModuleNotFoundError in the notebook
@contextmanager
def _database_connection(connection=None):
    """Provide a database connection context."""
    if connection is not None:
        yield connection
    else:
        # Defaulting to an in-memory database or a local db file for illustration
        con = sqlite3.connect("tournament.db")
        con.row_factory = sqlite3.Row
        try:
            yield con
        finally:
            con.close()


def _result(status, message, data=None):
    """Helper to return structured action results."""
    result_dict = {"status": status, "message": message}
    if data is not None:
        result_dict["data"] = data
    return result_dict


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
            "SELECT score_id FROM scores WHERE match_id = ?",
            (match_id,)
        ).fetchone()

        new_status = "COMPLETED" if score else "SCHEDULED"

    con.execute(
        "UPDATE matches SET status = ? WHERE match_id = ?",
        (new_status, match_id)
    )


def raise_dispute(match_id, raised_by, description, connection=None):
    """Raise a dispute about a tournament match."""
    if not isinstance(raised_by, str) or not raised_by.strip():
        return _result("error", "The name of the person raising the dispute is required.")

    if not isinstance(description, str) or not description.strip():
        return _result("error", "Please provide a dispute description.")

    try:
        with _database_connection(connection) as con:
            with con:
                match = con.execute(
                    "SELECT match_id, status FROM matches WHERE match_id = ?",
                    (match_id,)
                ).fetchone()

                if match is None:
                    return _result("error", "Match not found.")

                if match["status"] in ("CANCELLED", "FINALIZED"):
                    return _result(
                        "error",
                        "A dispute cannot be raised for a cancelled or finalized match."
                    )

                cursor = con.execute(
                    """
                    INSERT INTO disputes (match_id, raised_by, description)
                    VALUES (?, ?, ?)
                    """,
                    (match_id, raised_by.strip(), description.strip())
                )

                con.execute(
                    "UPDATE matches SET status = 'DISPUTED' WHERE match_id = ?",
                    (match_id,)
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

                return _result(
                    "success",
                    "Dispute raised successfully.",
                    dict(dispute)
                )

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")


def update_dispute_status(dispute_id, new_status, connection=None):
    """
    Move an OPEN dispute to UNDER_REVIEW or REJECTED.

    RESOLVED disputes must be handled through resolve_dispute().
    """
    allowed_statuses = {"UNDER_REVIEW", "REJECTED"}

    if new_status not in allowed_statuses:
        return _result(
            "error",
            "Status must be UNDER_REVIEW or REJECTED."
        )

    try:
        with _database_connection(connection) as con:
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
                    return _result("error", "Dispute not found.")

                if dispute["status"] not in ("OPEN", "UNDER_REVIEW"):
                    return _result(
                        "error",
                        "This dispute is already closed."
                    )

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

                return _result(
                    "success",
                    f"Dispute status changed to {new_status}.",
                    {
                        "dispute_id": dispute_id,
                        "status": new_status
                    }
                )

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")


def resolve_dispute(
    dispute_id,
    resolution,
    connection=None,
    admin_authorized=False
):
    """
    Resolve a dispute after the application verifies administrator access.

    IMPORTANT:
    admin_authorized must only be True after checking the authenticated
    user's administrator role in the application. The supplied schema
    does not contain a users or roles table, so this module cannot perform
    that authentication itself.
    """
    if admin_authorized is not True:
        return _result(
            "error",
            "Administrator authorization is required to resolve disputes."
        )

    if not isinstance(resolution, str) or not resolution.strip():
        return _result("error", "Please provide the dispute resolution.")

    try:
        with _database_connection(connection) as con:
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
                    return _result("error", "Dispute not found.")

                if dispute["status"] not in ("OPEN", "UNDER_REVIEW"):
                    return _result(
                        "error",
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

                return _result(
                    "success",
                    "Dispute resolved successfully.",
                    {
                        "dispute_id": dispute_id,
                        "status": "RESOLVED",
                        "resolution": resolution.strip()
                    }
                )

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")
        
