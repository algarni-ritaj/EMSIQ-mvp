from datetime import datetime

from flask import Blueprint, g, jsonify, request

from app.auth import DEMO_USERS, require_role
from app.db import get_db
from app.services import audit
from app.services import cases as svc
from app.services.catalog import reason_label
from app.services.merge import mask_id

bp = Blueprint("supervisor", __name__, url_prefix="/api/review")

OUTCOMES = {"appropriate": "Access appropriate", "follow_up": "Needs follow-up"}


def _review(case_id):
    row = get_db().execute("SELECT * FROM reviews WHERE case_id = ?", (case_id,)).fetchone()
    if row is None:
        return None
    return {**dict(row), "outcome_label": OUTCOMES.get(row["outcome"], row["outcome"])}


@bp.get("/cases")
@require_role("supervisor")
def list_cases():
    rows = get_db().execute("SELECT id FROM cases ORDER BY created_at DESC LIMIT 100").fetchall()
    items = []
    for row in rows:
        case = svc.load_case(row["id"])
        paramedic = DEMO_USERS.get(case["created_by"], {})
        items.append(
            {
                "id": case["id"],
                "created_at": case["created_at"],
                "status": case["status"],
                "paramedic": paramedic.get("name"),
                "unit": case.get("unit"),
                "reason": reason_label(case["reason"]),
                "patient": mask_id(case["national_id"]) or "Unidentified",
                "identified": bool(case["identified"]),
                "overrides": sum(1 for i in case["state"]["interventions"] if i.get("override")),
                "review": _review(case["id"]),
            }
        )
    return jsonify(cases=items)


@bp.get("/cases/<case_id>")
@require_role("supervisor")
def case_detail(case_id):
    case = svc.load_case(case_id)
    if case is None:
        return jsonify(error="Case not found."), 404
    audit.record(g.user, "review_opened", case_id, case["national_id"])
    get_db().commit()
    paramedic = DEMO_USERS.get(case["created_by"], {})
    state = case["state"]
    summary = state.get("summary") if case["identified"] else None
    entries = audit.list_entries(case_id)
    confirmed = next((e for e in entries if e["action"] == "identity_confirmed"), None)
    time_to_history = None
    if confirmed:
        started = datetime.fromisoformat(case["created_at"])
        time_to_history = int((datetime.fromisoformat(confirmed["at"]) - started).total_seconds())
    return jsonify(
        case={
            "id": case["id"],
            "created_at": case["created_at"],
            "closed_at": case.get("closed_at"),
            "status": case["status"],
            "paramedic": paramedic.get("name"),
            "unit": case.get("unit"),
            "reason": reason_label(case["reason"]),
            "reason_note": case.get("reason_note"),
            "patient": mask_id(case["national_id"]) or "Unidentified",
            "identity": (summary or {}).get("identity"),
            "providers": state.get("providers", []),
            "interventions": state.get("interventions", []),
            "alerts": svc.case_alerts(case),
            "handover": svc.handover_for_case(case_id),
            "lookup_ms": state.get("lookup_ms"),
            "time_to_history_s": time_to_history,
        },
        audit=entries,
        review=_review(case_id),
    )


@bp.post("/cases/<case_id>")
@require_role("supervisor")
def save_review(case_id):
    case = svc.load_case(case_id)
    if case is None:
        return jsonify(error="Case not found."), 404
    body = request.get_json(silent=True) or {}
    outcome = body.get("outcome")
    if outcome not in OUTCOMES:
        return jsonify(error="Choose a review outcome."), 400
    note = str(body.get("note") or "").strip()[:500]
    db = get_db()
    db.execute(
        "INSERT OR REPLACE INTO reviews (case_id, reviewed_at, reviewer, outcome, note) VALUES (?, ?, ?, ?, ?)",
        (case_id, audit.now_iso(), g.user["id"], outcome, note),
    )
    audit.record(g.user, "review_saved", case_id, case["national_id"], outcome=outcome)
    db.commit()
    return jsonify(review=_review(case_id))


@bp.get("/audit")
@require_role("supervisor")
def audit_log():
    entries = audit.list_entries()
    for entry in entries:
        entry["patient_ref"] = mask_id(entry["patient_ref"]) if entry["patient_ref"] else None
        entry["user_name"] = DEMO_USERS.get(entry["user_id"], {}).get("name", entry["user_id"])
    return jsonify(entries=entries)
