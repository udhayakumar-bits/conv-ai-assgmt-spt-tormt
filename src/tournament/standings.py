
import sqlite3

from score_manager import _database_connection, _result


def calculate_standings(connection=None):
    """
    Calculate standings for all teams.

    Points:
        Win  = 3
        Draw = 1
        Loss = 0

    Disputed, scheduled and cancelled matches are not included.
    Teams with no completed matches are included with zero statistics.
    """
    try:
        with _database_connection(connection) as con:

            teams = con.execute(
                """
                SELECT team_id, team_name
                FROM teams
                ORDER BY team_name
                """
            ).fetchall()

            standings = {}

            # Initialize every team, including teams with no matches.
            for team in teams:
                standings[team["team_id"]] = {
                    "team_id": team["team_id"],
                    "team_name": team["team_name"],
                    "played": 0,
                    "won": 0,
                    "drawn": 0,
                    "lost": 0,
                    "goals_for": 0,
                    "goals_against": 0,
                    "goal_difference": 0,
                    "points": 0
                }

            matches = con.execute(
                """
                SELECT
                    m.team_a_id,
                    m.team_b_id,
                    s.team_a_score,
                    s.team_b_score
                FROM matches AS m
                INNER JOIN scores AS s
                    ON m.match_id = s.match_id
                WHERE m.status IN ('COMPLETED', 'FINALIZED')
                """
            ).fetchall()

            for match in matches:
                team_a_id = match["team_a_id"]
                team_b_id = match["team_b_id"]

                score_a = match["team_a_score"]
                score_b = match["team_b_score"]

                # Skip inconsistent records referencing missing teams.
                if team_a_id not in standings or team_b_id not in standings:
                    continue

                team_a = standings[team_a_id]
                team_b = standings[team_b_id]

                team_a["played"] += 1
                team_b["played"] += 1

                team_a["goals_for"] += score_a
                team_a["goals_against"] += score_b

                team_b["goals_for"] += score_b
                team_b["goals_against"] += score_a

                if score_a > score_b:
                    team_a["won"] += 1
                    team_b["lost"] += 1
                    team_a["points"] += 3

                elif score_b > score_a:
                    team_b["won"] += 1
                    team_a["lost"] += 1
                    team_b["points"] += 3

                else:
                    team_a["drawn"] += 1
                    team_b["drawn"] += 1
                    team_a["points"] += 1
                    team_b["points"] += 1

            # Calculate goal difference for every team.
            for team in standings.values():
                team["goal_difference"] = (
                    team["goals_for"] - team["goals_against"]
                )

            # Sort by points, goal difference, goals scored and team name.
            ordered_standings = sorted(
                standings.values(),
                key=lambda team: (
                    -team["points"],
                    -team["goal_difference"],
                    -team["goals_for"],
                    team["team_name"].lower()
                )
            )

            # Add tournament position.
            for position, team in enumerate(ordered_standings, start=1):
                team["position"] = position

            return _result(
                "success",
                "Tournament standings calculated successfully.",
                ordered_standings
            )

    except sqlite3.Error as error:
        return _result("error", f"Database error: {error}")
        
