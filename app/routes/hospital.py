from flask import Blueprint, g, jsonify

from app.auth import require_role
from app.db import get_db, loads
from app.services import audit
from app.services.catalog import hospital_by_id

bp = Blueprint("hospital", __name__, url_prefix="/api/handovers")


def _serialize(row) -> dict:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "sent_at": row["sent_at"],
        "eta_minutes": row["eta_minutes"],
        "received_at": row["received_at"],
        "content": loads(row["content"]),
    }


@bp.get("")
@require_role("hospital")
def list_handovers():
    rows = (
        get_db()
        .execute(
            "SELECT * FROM handovers WHERE hospital_id = ? ORDER BY sent_at DESC LIMIT 30",
            (g.user["hospital_id"],),
        )
        .fetchall()
    )
    hospital = hospital_by_id(g.user["hospital_id"])
    return jsonify(hospital=hospital, handovers=[_serialize(r) for r in rows])


@bp.post("/<handover_id>/receive")
@require_role("hospital")
def receive(handover_id):
    db = get_db()
    row = db.execute(
        "SELECT * FROM handovers WHERE id = ? AND hospital_id = ?", (handover_id, g.user["hospital_id"])
    ).fetchone()
    if row is None:
        return jsonify(error="Handover not found."), 404
    if row["received_at"] is None:
        db.execute(
            "UPDATE handovers SET received_at = ?, received_by = ? WHERE id = ?",
            (audit.now_iso(), g.user["id"], handover_id),
        )
        audit.record(g.user, "handover_received", row["case_id"], None, handover=handover_id)
        db.commit()
    row = db.execute("SELECT * FROM handovers WHERE id = ?", (handover_id,)).fetchone()
    return jsonify(handover=_serialize(row))
