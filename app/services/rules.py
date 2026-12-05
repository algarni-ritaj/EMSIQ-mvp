"""Deterministic risk rules.

Every alert says what triggered it (evidence) and which protocol it comes from.
Protocol references are placeholders until approved protocols are supplied.
Alerts are considerations only; the paramedic decides.
"""

from app.services.catalog import ALLERGY_MAP, TRAUMA_COMPLAINTS
from app.services.news2 import news2

SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}

PROTOCOLS = {
    "anticoag": "PLACEHOLDER: Trauma and anticoagulation protocol",
    "antiplatelet": "PLACEHOLDER: Trauma and anticoagulation protocol",
    "airway": "PLACEHOLDER: Airway management protocol",
    "shock": "PLACEHOLDER: Shock assessment protocol",
    "hypoglycaemia": "PLACEHOLDER: Hypoglycaemia protocol",
    "hyperglycaemia": "PLACEHOLDER: Hyperglycaemia protocol",
    "news2": "PLACEHOLDER: Deteriorating patient / NEWS2 escalation",
    "oxygen": "PLACEHOLDER: Oxygen therapy protocol",
    "device": "PLACEHOLDER: Cardiac arrest and implanted devices",
    "pde5": "PLACEHOLDER: Acute coronary syndrome protocol",
    "allergy": "PLACEHOLDER: Medicine administration and allergies",
    "interaction": "PLACEHOLDER: Medicine administration and interactions",
    "identity": "PLACEHOLDER: Patient identification policy",
    "conflict": "PLACEHOLDER: Medicine reconciliation policy",
}


def _alert(alert_id, severity, title, consider, evidence, protocol_key):
    return {
        "id": alert_id,
        "severity": severity,
        "title": title,
        "consider": consider,
        "evidence": evidence,
        "protocol": PROTOCOLS[protocol_key],
    }


def _meds(summary, med_class):
    if not summary:
        return []
    return [m for m in summary.get("medications", []) if m["class"] == med_class]


def _med_evidence(med):
    providers = ", ".join(sorted({s["provider"] for s in med["sources"]}))
    label = f" ({med['class_label'].lower()})" if med.get("class_label") else ""
    return {"text": f"Takes {med['name']}{label}", "source": providers}


def _reduced_consciousness(v):
    if not v:
        return False
    return (v.get("gcs") is not None and v["gcs"] < 15) or (v.get("avpu") not in (None, "A"))


def sort_alerts(alerts):
    return sorted(alerts, key=lambda a: SEVERITY_ORDER[a["severity"]])


def compute_alerts(summary: dict | None, complaints: list[str], vitals: dict | None) -> list[dict]:
    alerts = []
    complaints = set(complaints or [])
    v = vitals or {}

    if summary and summary.get("identity_mismatch"):
        fields = ", ".join(sorted({m["field"].replace("_", " ") for m in summary["identity_mismatch"]}))
        alerts.append(
            _alert(
                "identity-mismatch",
                "critical",
                "Identity details differ between providers",
                "Confirm identity before relying on these records.",
                [{"text": f"Different {fields}", "source": "Provider records"}],
                "identity",
            )
        )

    # Blood thinners
    for med in _meds(summary, "anticoagulant"):
        triggers = []
        if complaints & TRAUMA_COMPLAINTS:
            triggers.append("Fall or injury reported")
        if "stroke" in complaints:
            triggers.append("Stroke symptoms reported")
        if _reduced_consciousness(v):
            triggers.append("Reduced consciousness")
        if triggers:
            alerts.append(
                _alert(
                    f"anticoag-{med['name'].lower()}",
                    "critical",
                    "Potential bleeding risk",
                    "Review the applicable protocol and confirm current medication status. "
                    "Consider an early pre-alert.",
                    [_med_evidence(med)] + [{"text": t, "source": "This case"} for t in triggers],
                    "anticoag",
                )
            )
        else:
            alerts.append(
                _alert(
                    f"anticoag-{med['name'].lower()}",
                    "info",
                    "Takes a blood thinner",
                    "Confirm current medication status. Bleeding may be harder to control.",
                    [_med_evidence(med)],
                    "anticoag",
                )
            )

    if complaints & TRAUMA_COMPLAINTS:
        for med in _meds(summary, "antiplatelet"):
            alerts.append(
                _alert(
                    f"antiplatelet-{med['name'].lower()}",
                    "warning",
                    "Increased bleeding risk",
                    "Bleeding may be harder to control.",
                    [_med_evidence(med), {"text": "Fall or injury reported", "source": "This case"}],
                    "antiplatelet",
                )
            )

    # Conflicting records for high-risk medicines
    if summary:
        for med in summary.get("medications", []):
            if med.get("conflict") and med.get("high_risk"):
                doses = "; ".join(f"{v['provider']}: {v['dose']}" for v in med["variants"])
                alerts.append(
                    _alert(
                        f"conflict-{med['name'].lower()}",
                        "warning",
                        f"Records differ: {med['name']} dose",
                        "Confirm the current dose with the patient, family or medicine packs.",
                        [{"text": doses, "source": "Provider records"}],
                        "conflict",
                    )
                )

    # Airway
    if (v.get("gcs") is not None and v["gcs"] <= 8) or v.get("avpu") in ("P", "U"):
        value = f"GCS {v['gcs']}" if v.get("gcs") is not None else f"AVPU {v['avpu']}"
        alerts.append(
            _alert(
                "airway",
                "critical",
                "Airway at risk",
                "Consider airway protection per protocol.",
                [{"text": value, "source": "Paramedic assessment"}],
                "airway",
            )
        )

    # Circulation
    beta_blockers = _meds(summary, "beta_blocker")
    if v.get("sbp") is not None and v["sbp"] < 90:
        evidence = [{"text": f"Systolic BP {v['sbp']}", "source": "Paramedic assessment"}]
        evidence += [_med_evidence(m) for m in beta_blockers]
        alerts.append(
            _alert(
                "low-bp",
                "critical",
                "Low blood pressure",
                "Consider shock assessment per protocol.",
                evidence,
                "shock",
            )
        )
    elif v.get("hr") is not None and v.get("sbp"):
        shock_index = v["hr"] / v["sbp"]
        if shock_index >= 1.0:
            alerts.append(
                _alert(
                    "shock-index",
                    "warning",
                    f"Shock index {shock_index:.1f}",
                    "Heart rate is higher than systolic pressure. Consider shock assessment.",
                    [{"text": f"HR {v['hr']}, systolic BP {v['sbp']}", "source": "Paramedic assessment"}],
                    "shock",
                )
            )

    if beta_blockers and (
        complaints & TRAUMA_COMPLAINTS
        or (v.get("sbp") is not None and v["sbp"] < 100)
        or (v.get("hr") is not None and v["hr"] < 50)
    ):
        alerts.append(
            _alert(
                "beta-blocker",
                "warning",
                "Heart rate may not rise with shock",
                "A normal heart rate does not rule out shock on a beta-blocker.",
                [_med_evidence(m) for m in beta_blockers],
                "shock",
            )
        )

    # Glucose
    glucose = v.get("glucose")
    if glucose is not None and glucose < 4.0:
        evidence = [{"text": f"Blood glucose {glucose} mmol/L", "source": "Paramedic assessment"}]
        evidence += [_med_evidence(m) for m in _meds(summary, "insulin") + _meds(summary, "sulfonylurea")]
        consider = "Consider glucose treatment per protocol."
        if len(evidence) > 1:
            consider += " Low glucose may come back after treatment."
        alerts.append(_alert("hypoglycaemia", "critical", "Low blood glucose", consider, evidence, "hypoglycaemia"))
    elif glucose is not None and glucose > 20:
        alerts.append(
            _alert(
                "hyperglycaemia",
                "warning",
                "Very high blood glucose",
                "Consider hyperglycaemia assessment per protocol.",
                [{"text": f"Blood glucose {glucose} mmol/L", "source": "Paramedic assessment"}],
                "hyperglycaemia",
            )
        )

    # Oxygen
    if v.get("spo2") is not None and v["spo2"] < 92:
        alerts.append(
            _alert(
                "low-spo2",
                "warning",
                "Low oxygen saturation",
                "Consider oxygen per protocol.",
                [{"text": f"SpO2 {v['spo2']}%", "source": "Paramedic assessment"}],
                "oxygen",
            )
        )

    # NEWS2
    score = news2(v)
    if score and score["score"] >= 5:
        severity = "critical" if score["score"] >= 7 else "warning"
        label = "high" if score["score"] >= 7 else "medium"
        note = "" if score["complete"] else " (some vital signs missing)"
        alerts.append(
            _alert(
                "news2",
                severity,
                f"NEWS2 {score['score']}: {label} risk",
                "Consider an early pre-alert to the receiving hospital.",
                [{"text": f"NEWS2 score {score['score']}{note}", "source": "Paramedic assessment"}],
                "news2",
            )
        )

    # Implanted devices
    if summary:
        for item in summary.get("procedures", []):
            if item["kind"] == "device" and item.get("device_type") in ("icd", "pacemaker"):
                alerts.append(
                    _alert(
                        f"device-{item['device_type']}",
                        "info",
                        "Implanted cardiac device",
                        "If pads are needed, place them away from the device.",
                        [{"text": item["name"], "source": ", ".join(s["provider"] for s in item["sources"])}],
                        "device",
                    )
                )

    if "chest_pain" in complaints:
        for med in _meds(summary, "pde5_inhibitor"):
            alerts.append(
                _alert(
                    f"pde5-{med['name'].lower()}",
                    "warning",
                    f"Takes {med['name']}",
                    "Ask when the last dose was taken before any nitrate (GTN).",
                    [_med_evidence(med), {"text": "Chest pain reported", "source": "This case"}],
                    "pde5",
                )
            )

    return sort_alerts(alerts)


def _allergy_match(allergy: dict, drug: dict):
    substance = " ".join(allergy["substance"].lower().split())
    drug_name = drug["name"].lower()
    classes = set(drug["classes"])
    mapping = ALLERGY_MAP.get(substance, {"exact": set(), "related": set()})
    if substance in drug_name or classes & mapping["exact"]:
        return "exact"
    if classes & mapping["related"]:
        return "related"
    return None


def medication_check(
    drug: dict,
    summary: dict | None,
    complaints: list[str],
    vitals: dict | None,
    interventions: list[dict],
) -> list[dict]:
    alerts = []
    v = vitals or {}
    classes = set(drug["classes"])

    if summary and summary.get("found"):
        for allergy in summary.get("allergies", []):
            match = _allergy_match(allergy, drug)
            if not match:
                continue
            sources = ", ".join(sorted({s["provider"] for s in allergy["sources"]}))
            reaction = f" ({allergy['reaction']})" if allergy.get("reaction") else ""
            evidence = [{"text": f"Allergy: {allergy['substance']}{reaction}", "source": sources}]
            if match == "exact":
                alerts.append(
                    _alert(
                        "allergy-exact",
                        "critical",
                        f"Recorded allergy: {allergy['substance']}",
                        "This medicine matches a recorded allergy.",
                        evidence,
                        "allergy",
                    )
                )
            else:
                severe = allergy.get("severity") == "severe"
                alerts.append(
                    _alert(
                        f"allergy-related-{allergy['substance'].lower()}",
                        "critical" if severe else "warning",
                        f"Related {'severe ' if severe else ''}allergy: {allergy['substance']}",
                        "A cross-reaction is possible.",
                        evidence,
                        "allergy",
                    )
                )
        if not summary["completeness"]["complete"]:
            missing = ", ".join(summary["completeness"]["unavailable"])
            alerts.append(
                _alert(
                    "records-incomplete",
                    "info",
                    "Allergy list may be incomplete",
                    f"Records from {missing} were not available.",
                    [{"text": f"{missing} unavailable", "source": "Record retrieval"}],
                    "allergy",
                )
            )
    else:
        alerts.append(
            _alert(
                "no-history",
                "info",
                "Allergies unknown",
                "No records are available for this patient.",
                [{"text": "No provider records", "source": "Record retrieval"}],
                "allergy",
            )
        )

    if "nitrate" in classes:
        for med in _meds(summary, "pde5_inhibitor"):
            alerts.append(
                _alert(
                    "nitrate-pde5",
                    "critical",
                    f"Takes {med['name']}",
                    "Nitrates with PDE5 inhibitors can cause severe low blood pressure.",
                    [_med_evidence(med)],
                    "interaction",
                )
            )
        if v.get("sbp") is not None and v["sbp"] < 90:
            alerts.append(
                _alert(
                    "nitrate-low-bp",
                    "critical",
                    f"Systolic BP is {v['sbp']}",
                    "Nitrates lower blood pressure further.",
                    [{"text": f"Systolic BP {v['sbp']}", "source": "Paramedic assessment"}],
                    "interaction",
                )
            )

    if classes & {"salicylate", "nsaid"}:
        for med in _meds(summary, "anticoagulant"):
            alerts.append(
                _alert(
                    "bleeding-interaction",
                    "warning",
                    f"Takes {med['name']}",
                    "Adds to bleeding risk.",
                    [_med_evidence(med)],
                    "interaction",
                )
            )
        if "nsaid" in classes and "salicylate" not in classes and summary:
            for condition in summary.get("conditions", []):
                if "kidney" in condition["name"].lower():
                    alerts.append(
                        _alert(
                            "nsaid-kidney",
                            "warning",
                            condition["name"],
                            "NSAIDs can worsen kidney function.",
                            [
                                {
                                    "text": condition["name"],
                                    "source": ", ".join(s["provider"] for s in condition["sources"]),
                                }
                            ],
                            "interaction",
                        )
                    )

    if "opioid" in classes:
        concerns = []
        if v.get("rr") is not None and v["rr"] < 10:
            concerns.append(f"Respiratory rate {v['rr']}")
        if _reduced_consciousness(v):
            concerns.append("Reduced consciousness")
        if v.get("sbp") is not None and v["sbp"] < 90:
            concerns.append(f"Systolic BP {v['sbp']}")
        if concerns:
            alerts.append(
                _alert(
                    "opioid-caution",
                    "warning",
                    "Breathing or circulation may be affected",
                    "Opioids can reduce breathing and blood pressure.",
                    [{"text": c, "source": "Paramedic assessment"} for c in concerns],
                    "interaction",
                )
            )

    if "antiarrhythmic" in classes:
        for med in _meds(summary, "beta_blocker"):
            alerts.append(
                _alert(
                    "amiodarone-beta-blocker",
                    "warning",
                    f"Takes {med['name']}",
                    "Heart rate may slow further.",
                    [_med_evidence(med)],
                    "interaction",
                )
            )

    for given in interventions or []:
        if given.get("item_id") == drug["id"]:
            alerts.append(
                _alert(
                    "already-given",
                    "info",
                    "Already given in this case",
                    f"{given['name']} {given.get('dose', '')} recorded earlier.".replace("  ", " "),
                    [{"text": f"Given at {given['at']}", "source": "This case"}],
                    "interaction",
                )
            )
            break

    return sort_alerts(alerts)
