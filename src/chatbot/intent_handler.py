"""Baseline keyword intent classifier; an LLM classifier can replace this later."""
KEYWORDS = {
 "CHECK_TEAM_AVAILABILITY": ("team available", "team availability", "check team"),
 "CHECK_GROUND_AVAILABILITY": ("ground available", "ground availability", "check ground"),
 "RAISE_DISPUTE": ("raise dispute", "dispute the score", "want to dispute"),
 "TRACK_DISPUTE": ("dispute status", "track dispute", "open disputes"),
 "RESOLVE_DISPUTE": ("resolve dispute", "close dispute"),
 "RECORD_SCORE": ("record score", "update score", "score is", "scored"),
 "VIEW_STANDINGS": ("standings", "points table", "league table", "leaderboard"),
 "VIEW_SCHEDULE": ("show schedule", "view schedule", "upcoming matches", "match schedule"),
 "SCHEDULE_MATCH": ("schedule", "book a match", "arrange a match", "create a match"),
}
def detect_intent(text: str) -> str:
    value = (text or "").strip().lower()
    for intent, phrases in KEYWORDS.items():
        if any(p in value for p in phrases):
            return intent
    return "UNKNOWN"
