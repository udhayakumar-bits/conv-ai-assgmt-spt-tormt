"""Response helpers; user-facing success must come from backend results."""
REQUIRED = {
 "SCHEDULE_MATCH": ["team_a", "team_b", "date", "start_time", "ground_name"],
 "CHECK_TEAM_AVAILABILITY": ["team_name", "date", "start_time"],
 "CHECK_GROUND_AVAILABILITY": ["ground_name", "date", "start_time"],
 "RECORD_SCORE": ["match_id", "team_a_score", "team_b_score"],
 "RAISE_DISPUTE": ["match_id"],
 "TRACK_DISPUTE": ["dispute_id"],
 "RESOLVE_DISPUTE": ["dispute_id"],
}
def ask_for_missing_information(intent, entities):
    return [x for x in REQUIRED.get(intent, []) if entities.get(x) is None]
def format_backend_result(result):
    return result.get("message", "Operation completed." if result.get("status") == "success" else "Operation failed.")
