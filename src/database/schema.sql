PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS teams (
 team_id INTEGER PRIMARY KEY AUTOINCREMENT, team_name TEXT NOT NULL UNIQUE,
 captain_name TEXT, contact TEXT
);
CREATE TABLE IF NOT EXISTS grounds (
 ground_id INTEGER PRIMARY KEY AUTOINCREMENT, ground_name TEXT NOT NULL UNIQUE,
 location TEXT, capacity INTEGER CHECK (capacity IS NULL OR capacity >= 0)
);
CREATE TABLE IF NOT EXISTS matches (
 match_id INTEGER PRIMARY KEY AUTOINCREMENT,
 team_a_id INTEGER NOT NULL REFERENCES teams(team_id),
 team_b_id INTEGER NOT NULL REFERENCES teams(team_id),
 ground_id INTEGER NOT NULL REFERENCES grounds(ground_id),
 match_date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'SCHEDULED'
 CHECK (status IN ('SCHEDULED','COMPLETED','DISPUTED','FINALIZED','CANCELLED')),
 CHECK (team_a_id <> team_b_id)
);
CREATE TABLE IF NOT EXISTS scores (
 score_id INTEGER PRIMARY KEY AUTOINCREMENT,
 match_id INTEGER NOT NULL UNIQUE REFERENCES matches(match_id),
 team_a_score INTEGER NOT NULL CHECK (team_a_score >= 0),
 team_b_score INTEGER NOT NULL CHECK (team_b_score >= 0),
 recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS disputes (
 dispute_id INTEGER PRIMARY KEY AUTOINCREMENT,
 match_id INTEGER NOT NULL REFERENCES matches(match_id),
 raised_by TEXT NOT NULL, description TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'OPEN'
 CHECK (status IN ('OPEN','UNDER_REVIEW','RESOLVED','REJECTED')),
 resolution TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 resolved_at TEXT
);
