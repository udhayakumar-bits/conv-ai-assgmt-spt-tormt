PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS teams (
 team_id INTEGER PRIMARY KEY AUTOINCREMENT, team_name TEXT NOT NULL UNIQUE,
 captain_name TEXT, contact TEXT
);
CREATE TABLE IF NOT EXISTS pitches (
 pitch_id INTEGER PRIMARY KEY AUTOINCREMENT, pitch_name TEXT NOT NULL UNIQUE,
 location TEXT, capacity INTEGER CHECK (capacity IS NULL OR capacity >= 0)
);
CREATE TABLE IF NOT EXISTS matches (
 match_id INTEGER PRIMARY KEY AUTOINCREMENT,
 team_a_id INTEGER NOT NULL REFERENCES teams(team_id),
 team_b_id INTEGER NOT NULL REFERENCES teams(team_id),
 pitch_id INTEGER NOT NULL REFERENCES pitches(pitch_id),
 match_day INTEGER NOT NULL CHECK (match_day BETWEEN 1 AND 60),
 slot_start TEXT NOT NULL,
 team_a_score INTEGER CHECK (team_a_score IS NULL OR team_a_score >= 0),
 team_b_score INTEGER CHECK (team_b_score IS NULL OR team_b_score >= 0),
 status TEXT NOT NULL DEFAULT 'SCHEDULED'
 CHECK (status IN ('SCHEDULED','COMPLETED','DISPUTED','FINALIZED','CANCELLED')),
 CHECK (team_a_id <> team_b_id)
);
CREATE TABLE IF NOT EXISTS maintenance_blocks (
 block_id INTEGER PRIMARY KEY AUTOINCREMENT,
 pitch_id INTEGER NOT NULL REFERENCES pitches(pitch_id),
 match_day INTEGER NOT NULL CHECK (match_day BETWEEN 1 AND 60),
 reason TEXT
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
CREATE TABLE IF NOT EXISTS audit_log (
 audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
 actor_role TEXT NOT NULL, action TEXT NOT NULL,
 entity TEXT, entity_id INTEGER, details TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TABLE IF NOT EXISTS pending_actions (
 action_id INTEGER PRIMARY KEY AUTOINCREMENT,
 actor_role TEXT NOT NULL, intent TEXT NOT NULL, payload TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
