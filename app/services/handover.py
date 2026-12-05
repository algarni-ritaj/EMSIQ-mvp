"""Structured handover (ATMIST plus history). Built only from recorded facts."""

from app.services.catalog import complaint_label
from app.services.news2 import news2


def _patient_line(case: dict) -> dict:
    summary = case["state"].get("summary")
    identity = (summary or {}).get("identity")
    if identity:
        return {
            "identified": True,
            "name": identity["full_name"],
            "age": identity["age"],
            "sex": identity["sex"],
            "national_id_masked": identity["national_id_masked"],
            "blood_type": (identity.get("blood_type") or {}).get("value"),
        }
    estimate = case["state"].get("estimate") or {}
    return {
        "identified": False,
        "name": "Unidentified patient",
        "age": estimate.get("age"),
        "age_estimated": True,
        "sex": estimate.get("sex"),
        "national_id_masked": None,
        "blood_type": None,
    }


def _history(summary: dict | None) -> dict:
    if not summary or not summary.get("found"):
        return {"available": False}
    return {
        "available": True,
        "allergies": [
            {
                "substance": a["substance"],
                "reaction": a.get("reaction"),
                "severity": a.get("severity"),
                "sources": a["sources"],
            }
            for a in summary["allergies"]
        ],
        "medications": [
            {
                "name": m["name"],
                "class_label": m.get("class_label"),
                "high_risk": m["high_risk"],
                "dose": m.get("dose"),
                "conflict": m["conflict"],
                "variants": m["variants"],
            }
            for m in summary["medications"]
        ],
        "conditions": summary["conditions"],
        "procedures": summary["procedures"],
    }


def build_handover(case: dict, alerts: list[dict], unit: str | None, paramedic: str) -> dict:
    state = case["state"]
    latest = state["vitals"][-1] if state.get("vitals") else None
    summary = state.get("summary")
    completeness = (summary or {}).get("completeness") or {}
    return {
        "case_id": case["id"],
        "unit": unit,
        "paramedic": paramedic,
        "patient": _patient_line(case),
        "atmist": {
            "time": case["created_at"],
            "mechanism": [complaint_label(c) for c in state.get("complaints", [])],
            "findings": state.get("findings") or "",
            "signs": latest,
            "signs_count": len(state.get("vitals", [])),
            "news2": news2(latest),
            "treatment": state.get("interventions", []),
        },
        "alerts": [
            {"severity": a["severity"], "title": a["title"], "consider": a["consider"]}
            for a in alerts
            if a["severity"] in ("critical", "warning")
        ],
        "history": _history(summary),
        "records": {
            "providers": state.get("providers", []),
            "complete": completeness.get("complete", False),
            "has_stale": completeness.get("has_stale", False),
        },
        "overview": state.get("overview"),
    }
