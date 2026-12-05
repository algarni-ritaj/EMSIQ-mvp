import time
from datetime import UTC, datetime

from flask import Blueprint, current_app, g, jsonify, request

from app.auth import require_role
from app.db import dumps, get_db
from app.services import audit, catalog, rules
from app.services import cases as svc
from app.services.handover import build_handover
from app.services.merge import build_summary, mask_id, provider_status
from app.services.overview import build_overview
from app.services.retrieval import fetch_from_providers

bp = Blueprint("paramedic", __name__, url_prefix="/api/cases")


def _settings():
    return current_app.config["SETTINGS"]


def _own_case(case_id: str):
    case = svc.load_case(case_id)
    if case is None or case["created_by"] != g.user["id"]:
        return None, (jsonify(error="Case not found."), 404)
    return case, None


def _editable(case):
    if case["status"] not in svc.EDITABLE:
        return jsonify(error="This case can no longer be changed."), 409
    return None


def _refresh_overview(case):
    case["state"]["overview"] = build_overview(_settings(), case["state"])


def _respond(case, status=200):
    get_db().commit()
    return jsonify(case=svc.paramedic_view(case)), status


@bp.get("")
@require_role("paramedic")
def list_cases():
    rows = (
        get_db()
        .execute("SELECT id FROM cases WHERE created_by = ? ORDER BY created_at DESC LIMIT 20", (g.user["id"],))
        .fetchall()
    )
    items = []
    for row in rows:
        case = svc.load_case(row["id"])
        items.append(
            {
                "id": case["id"],
                "created_at": case["created_at"],
                "status": case["status"],
                "label": svc.list_label(case) if case["status"] != "closed" else "Closed case",
            }
        )
    return jsonify(cases=items)


def _check_lookup(body):
    reason = body.get("reason")
    if reason not in {r["id"] for r in catalog.ACCESS_REASONS}:
        return None, None, (jsonify(error="Choose a reason for emergency access."), 400)
    national_id = str(body.get("national_id", "")).strip()
    if not svc.ID_PATTERN.match(national_id):
        return None, None, (jsonify(error="Enter a 10-digit ID that starts with 1 or 2."), 400)
    return national_id, reason, None


def _lookup(case, national_id, reason, note):
    settings = _settings()
    started = time.monotonic()
    results = fetch_from_providers(national_id, current_app.config["PROVIDERS"], settings.provider_timeout_seconds)
    lookup_ms = int((time.monotonic() - started) * 1000)
    summary = build_summary(national_id, results, datetime.now(UTC).date(), settings.stale_after_days)
    case["national_id"] = national_id
    case["reason"] = reason
    case["reason_note"] = note
    case["identified"] = False
    case["state"]["summary"] = summary
    case["state"]["providers"] = provider_status(results)
    case["state"]["lookup_ms"] = lookup_ms
    case["status"] = "verify" if summary["found"] else "active"
    audit.record(
        g.user,
        "record_lookup",
        case["id"],
        national_id,
        reason=reason,
        reason_note=note,
        lookup_ms=lookup_ms,
        providers={p["provider"]: p["status"] for p in case["state"]["providers"]},
    )


@bp.post("")
@require_role("paramedic")
def create_case():
    body = request.get_json(silent=True) or {}
    unidentified = bool(body.get("unidentified"))
    if not unidentified:
        national_id, reason, error = _check_lookup(body)
        if error:
            return error

    case = {
        "id": svc.new_case_id(),
        "created_at": audit.now_iso(),
        "created_by": g.user["id"],
        "unit": g.user.get("unit"),
        "identified": False,
        "national_id": None,
        "reason": "",
        "reason_note": "",
        "state": svc.empty_state(),
        "status": "active",
    }
    svc.insert_case(case)
    if unidentified:
        audit.record(g.user, "case_started_unidentified", case["id"], None)
    else:
        _lookup(case, national_id, reason, (body.get("reason_note") or "").strip()[:200])

    _refresh_overview(case)
    svc.save_case(case)
    return _respond(case, 201)


@bp.post("/<case_id>/lookup")
@require_role("paramedic")
def lookup_later(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    if case["identified"]:
        return jsonify(error="This patient is already identified."), 409
    national_id, reason, error = _check_lookup(request.get_json(silent=True) or {})
    if error:
        return error
    _lookup(case, national_id, reason, ((request.get_json(silent=True) or {}).get("reason_note") or "").strip()[:200])
    _refresh_overview(case)
    svc.save_case(case)
    return _respond(case)


@bp.get("/<case_id>")
@require_role("paramedic")
def get_case(case_id):
    case, error = _own_case(case_id)
    if error:
        return error
    return jsonify(case=svc.paramedic_view(case))


@bp.post("/<case_id>/confirm")
@require_role("paramedic")
def confirm_identity(case_id):
    case, error = _own_case(case_id)
    if error:
        return error
    if case["status"] != "verify":
        return jsonify(error="Identity is already settled for this case."), 409
    confirmed = bool((request.get_json(silent=True) or {}).get("confirmed"))
    if confirmed and case["state"]["summary"].get("identity_mismatch"):
        return jsonify(error="Providers disagree on this patient's identity. Records cannot be used."), 409
    if confirmed:
        case["identified"] = True
        audit.record(g.user, "identity_confirmed", case["id"], case["national_id"])
    else:
        case["state"]["summary"] = None
        case["state"]["providers"] = []
        case["identified"] = False
        audit.record(g.user, "identity_rejected", case["id"], case["national_id"])
    case["status"] = "active"
    _refresh_overview(case)
    svc.save_case(case)
    return _respond(case)


@bp.put("/<case_id>/assessment")
@require_role("paramedic")
def update_assessment(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    body = request.get_json(silent=True) or {}
    known = {c["id"] for c in catalog.COMPLAINTS}
    state = case["state"]
    if "complaints" in body:
        state["complaints"] = [c for c in body["complaints"] if c in known]
    if "findings" in body:
        state["findings"] = str(body["findings"] or "").strip()[:500]
    if "estimate" in body and not case["identified"]:
        estimate = body["estimate"] or {}
        age = estimate.get("age")
        state["estimate"] = {
            "age": int(age) if str(age or "").isdigit() and 0 < int(age) < 120 else None,
            "sex": estimate.get("sex") if estimate.get("sex") in ("male", "female") else None,
        }
    audit.record(g.user, "assessment_updated", case["id"], case["national_id"], complaints=state["complaints"])
    _refresh_overview(case)
    svc.save_case(case)
    return _respond(case)


@bp.post("/<case_id>/vitals")
@require_role("paramedic")
def add_vitals(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    clean, errors = svc.clean_vitals(request.get_json(silent=True) or {})
    if errors:
        return jsonify(error=" ".join(errors)), 400
    clean["at"] = audit.now_iso()
    case["state"]["vitals"].append(clean)
    audit.record(g.user, "vitals_recorded", case["id"], case["national_id"], vitals=clean)
    _refresh_overview(case)
    svc.save_case(case)
    return _respond(case, 201)


@bp.post("/<case_id>/medication-check")
@require_role("paramedic")
def medication_check(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    drug = catalog.drug_by_id((request.get_json(silent=True) or {}).get("drug_id", ""))
    if drug is None:
        return jsonify(error="Unknown medicine."), 400
    state = case["state"]
    alerts = rules.medication_check(
        drug, state.get("summary"), state.get("complaints"), svc.latest_vitals(case), state["interventions"]
    )
    audit.record(
        g.user,
        "medicine_checked",
        case["id"],
        case["national_id"],
        drug=drug["name"],
        alerts=[a["id"] for a in alerts],
    )
    get_db().commit()
    return jsonify(drug=drug, alerts=alerts)


@bp.post("/<case_id>/interventions")
@require_role("paramedic")
def add_intervention(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    body = request.get_json(silent=True) or {}
    state = case["state"]
    kind = body.get("kind")
    alerts = []
    if kind == "drug":
        item = catalog.drug_by_id(body.get("item_id", ""))
        if item is None:
            return jsonify(error="Unknown medicine."), 400
        alerts = rules.medication_check(
            item, state.get("summary"), state.get("complaints"), svc.latest_vitals(case), state["interventions"]
        )
        critical = {a["id"] for a in alerts if a["severity"] == "critical"}
        reviewed = set(body.get("reviewed_alert_ids") or [])
        if not critical <= reviewed:
            return jsonify(error="Review the alerts for this medicine first.", alerts=alerts), 409
    elif kind == "procedure":
        item = catalog.procedure_by_id(body.get("item_id", ""))
        if item is None:
            return jsonify(error="Unknown procedure."), 400
    else:
        return jsonify(error="Choose a medicine or a procedure."), 400

    entry = {
        "kind": kind,
        "item_id": item["id"],
        "name": item["name"],
        "dose": str(body.get("dose") or "").strip()[:40],
        "note": str(body.get("note") or "").strip()[:200],
        "at": audit.now_iso(),
        "alerts_shown": [{"id": a["id"], "severity": a["severity"], "title": a["title"]} for a in alerts],
        "override": any(a["severity"] == "critical" for a in alerts),
    }
    state["interventions"].append(entry)
    audit.record(
        g.user,
        "medicine_given" if kind == "drug" else "procedure_done",
        case["id"],
        case["national_id"],
        item=item["name"],
        dose=entry["dose"],
        override=entry["override"],
        alerts=[a["id"] for a in alerts],
        note=entry["note"],
    )
    svc.save_case(case)
    return _respond(case, 201)


@bp.post("/<case_id>/alerts/<alert_id>/ack")
@require_role("paramedic")
def acknowledge_alert(case_id, alert_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    if alert_id not in {a["id"] for a in svc.case_alerts(case)}:
        return jsonify(error="Alert not found."), 404
    case["state"]["acks"][alert_id] = {"by": g.user["id"], "at": audit.now_iso()}
    audit.record(g.user, "alert_acknowledged", case["id"], case["national_id"], alert=alert_id)
    svc.save_case(case)
    return _respond(case)


@bp.get("/<case_id>/handover")
@require_role("paramedic")
def handover_preview(case_id):
    case, error = _own_case(case_id)
    if error:
        return error
    if case["status"] in ("verify", "closed"):
        return jsonify(error="No handover available."), 409
    content = build_handover(case, svc.case_alerts(case), case.get("unit"), g.user["name"])
    return jsonify(handover=content)


@bp.post("/<case_id>/handover")
@require_role("paramedic")
def send_handover(case_id):
    case, error = _own_case(case_id)
    if error or (error := _editable(case)):
        return error
    body = request.get_json(silent=True) or {}
    hospital = catalog.hospital_by_id(body.get("hospital_id", ""))
    if hospital is None:
        return jsonify(error="Choose the receiving hospital."), 400
    eta = body.get("eta_minutes")
    eta = int(eta) if str(eta or "").isdigit() and int(eta) <= 240 else None
    content = build_handover(case, svc.case_alerts(case), case.get("unit"), g.user["name"])
    handover_id = f"H-{case['id']}"
    get_db().execute(
        """INSERT INTO handovers (id, case_id, hospital_id, sent_at, sent_by, eta_minutes, content)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (handover_id, case["id"], hospital["id"], audit.now_iso(), g.user["id"], eta, dumps(content)),
    )
    case["status"] = "handed_over"
    audit.record(
        g.user,
        "handover_sent",
        case["id"],
        case["national_id"],
        hospital=hospital["name"],
        eta_minutes=eta,
    )
    svc.save_case(case)
    return _respond(case, 201)


@bp.post("/<case_id>/close")
@require_role("paramedic")
def close_case(case_id):
    case, error = _own_case(case_id)
    if error:
        return error
    if case["status"] == "closed":
        return jsonify(error="Case is already closed."), 409
    case["status"] = "closed"
    case["closed_at"] = audit.now_iso()
    audit.record(g.user, "case_closed", case["id"], case["national_id"], patient=mask_id(case["national_id"]))
    svc.save_case(case)
    return _respond(case)
