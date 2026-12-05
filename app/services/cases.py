import re
import secrets
from datetime import UTC, datetime

from app.db import dumps, get_db, loads
from app.services import rules
from app.services.catalog import hospital_by_id, reason_label
from app.services.news2 import news2

ID_PATTERN = re.compile(r"^[12]\d{9}$")
EDITABLE = {"active"}

VITAL_LIMITS = {
    "rr": (0, 80),
    "spo2": (50, 100),
    "sbp": (30, 300),
    "dbp": (10, 200),
    "hr": (0, 300),
    "temp": (25, 45),
    "gcs": (3, 15),
    "glucose": (0.5, 50),
    "pain": (0, 10),
}
INTEGER_VITALS = {"rr", "spo2", "sbp", "dbp", "hr", "gcs", "pain"}
VITAL_NAMES = {
    "rr": "Respiratory rate",
    "spo2": "SpO2",
    "sbp": "Systolic BP",
    "dbp": "Diastolic BP",
    "hr": "Heart rate",
    "temp": "Temperature",
    "gcs": "GCS",
    "glucose": "Glucose",
    "pain": "Pain score",
}


def new_case_id() -> str:
    stamp = datetime.now(UTC).strftime("%m%d")
    return f"EMS-{stamp}-{secrets.token_hex(2).upper()}"


def empty_state() -> dict:
    return {
        "summary": None,
        "providers": [],
        "estimate": {},
        "complaints": [],
        "findings": "",
        "vitals": [],
        "interventions": [],
        "acks": {},
        "overview": None,
    }


def load_case(case_id: str) -> dict | None:
    row = get_db().execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if row is None:
        return None
    case = dict(row)
    case["state"] = loads(case["state"])
    return case


def save_case(case: dict) -> None:
    get_db().execute(
        """UPDATE cases SET status = ?, identified = ?, state = ?, closed_at = ?, national_id = ?,
           reason = ?, reason_note = ? WHERE id = ?""",
        (
            case["status"],
            int(case["identified"]),
            dumps(case["state"]),
            case.get("closed_at"),
            case.get("national_id"),
            case["reason"],
            case.get("reason_note"),
            case["id"],
        ),
    )


def insert_case(case: dict) -> None:
    get_db().execute(
        """INSERT INTO cases (id, created_at, created_by, unit, status, identified, national_id,
           reason, reason_note, state) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            case["id"],
            case["created_at"],
            case["created_by"],
            case.get("unit"),
            case["status"],
            int(case["identified"]),
            case.get("national_id"),
            case["reason"],
            case.get("reason_note"),
            dumps(case["state"]),
        ),
    )


def clean_vitals(payload: dict) -> tuple[dict, list[str]]:
    clean, errors = {}, []
    for key, (low, high) in VITAL_LIMITS.items():
        raw = payload.get(key)
        if raw in (None, ""):
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            errors.append(f"{VITAL_NAMES[key]} must be a number.")
            continue
        if not low <= value <= high:
            errors.append(f"{VITAL_NAMES[key]} must be between {low:g} and {high:g}.")
            continue
        clean[key] = int(round(value)) if key in INTEGER_VITALS else round(value, 1)
    avpu = payload.get("avpu")
    if avpu not in (None, ""):
        if avpu not in ("A", "C", "V", "P", "U"):
            errors.append("AVPU must be A, C, V, P or U.")
        else:
            clean["avpu"] = avpu
    if payload.get("on_oxygen") is not None:
        clean["on_oxygen"] = bool(payload["on_oxygen"])
    if not clean and not errors:
        errors.append("Enter at least one vital sign.")
    return clean, errors


def latest_vitals(case: dict) -> dict | None:
    vitals = case["state"].get("vitals") or []
    return vitals[-1] if vitals else None


def case_alerts(case: dict) -> list[dict]:
    state = case["state"]
    alerts = rules.compute_alerts(state.get("summary"), state.get("complaints"), latest_vitals(case))
    acks = state.get("acks", {})
    for alert in alerts:
        alert["acknowledged"] = alert["id"] in acks
    return alerts


def handover_for_case(case_id: str) -> dict | None:
    row = (
        get_db()
        .execute("SELECT * FROM handovers WHERE case_id = ? ORDER BY sent_at DESC LIMIT 1", (case_id,))
        .fetchone()
    )
    if row is None:
        return None
    hospital = hospital_by_id(row["hospital_id"])
    return {
        "id": row["id"],
        "hospital": hospital["name"] if hospital else row["hospital_id"],
        "sent_at": row["sent_at"],
        "eta_minutes": row["eta_minutes"],
        "received_at": row["received_at"],
    }


def paramedic_view(case: dict) -> dict:
    state = case["state"]
    base = {
        "id": case["id"],
        "status": case["status"],
        "created_at": case["created_at"],
        "unit": case.get("unit"),
        "reason": reason_label(case["reason"]),
        "identified": bool(case["identified"]),
        "handover": handover_for_case(case["id"]),
    }
    if case["status"] == "closed":
        return {**base, "message": "Case closed. Access to the patient record has ended."}

    summary = state.get("summary")
    if case["status"] == "verify":
        return {
            **base,
            "providers": state["providers"],
            "identity": summary["identity"],
            "identity_mismatch": summary.get("identity_mismatch", []),
        }

    latest = latest_vitals(case)
    return {
        **base,
        "providers": state["providers"],
        "summary": summary,
        "estimate": state.get("estimate") or {},
        "complaints": state.get("complaints", []),
        "findings": state.get("findings", ""),
        "vitals": state.get("vitals", []),
        "news2": news2(latest),
        "interventions": state.get("interventions", []),
        "alerts": case_alerts(case),
        "overview": state.get("overview"),
    }


def list_label(case: dict) -> str:
    if case["status"] == "verify":
        return "Checking identity"
    summary = case["state"].get("summary")
    identity = (summary or {}).get("identity")
    if case["identified"] and identity:
        return f"{identity['full_name']}, {identity['age']}"
    if summary and not summary["found"]:
        return "No records found"
    return "Unidentified patient"
