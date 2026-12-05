from datetime import UTC, datetime

from app.db import dumps, get_db, loads


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def record(user: dict, action: str, case_id: str | None = None, patient_ref: str | None = None, **detail) -> None:
    get_db().execute(
        "INSERT INTO audit_log (at, user_id, role, action, case_id, patient_ref, detail) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (now_iso(), user["id"], user["role"], action, case_id, patient_ref, dumps(detail)),
    )


def list_entries(case_id: str | None = None, limit: int = 300) -> list[dict]:
    db = get_db()
    if case_id:
        rows = db.execute("SELECT * FROM audit_log WHERE case_id = ? ORDER BY id", (case_id,)).fetchall()
    else:
        rows = db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [{**dict(r), "detail": loads(r["detail"])} for r in rows]
