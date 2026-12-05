import json
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL,
    unit TEXT,
    status TEXT NOT NULL,
    identified INTEGER NOT NULL,
    national_id TEXT,
    reason TEXT NOT NULL,
    reason_note TEXT,
    state TEXT NOT NULL,
    closed_at TEXT
);
CREATE TABLE IF NOT EXISTS handovers (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(id),
    hospital_id TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    sent_by TEXT NOT NULL,
    eta_minutes INTEGER,
    content TEXT NOT NULL,
    received_at TEXT,
    received_by TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    action TEXT NOT NULL,
    case_id TEXT,
    patient_ref TEXT,
    detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    case_id TEXT PRIMARY KEY REFERENCES cases(id),
    reviewed_at TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    outcome TEXT NOT NULL,
    note TEXT
);
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["SETTINGS"].database_path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    get_db().executescript(SCHEMA)


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def loads(value):
    return json.loads(value) if value else None
