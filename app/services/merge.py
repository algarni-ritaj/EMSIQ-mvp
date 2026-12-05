"""Builds the emergency summary from provider records.

Only emergency fields are kept (minimum necessary). Address, employer,
lab results and other fields are dropped here and never stored.
"""

from datetime import date

from app.services.catalog import HIGH_RISK_CLASSES, MEDICATION_CLASS_LABELS

CLASS_PRIORITY = {
    "anticoagulant": 0,
    "antiplatelet": 1,
    "insulin": 2,
    "sulfonylurea": 3,
    "pde5_inhibitor": 4,
    "beta_blocker": 5,
}


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        if len(value) == 4:
            return date(int(value), 1, 1)
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def age_on(dob: str | None, today: date) -> int | None:
    born = parse_date(dob)
    if not born:
        return None
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def mask_id(national_id: str | None) -> str:
    if not national_id:
        return ""
    return "•" * max(0, len(national_id) - 4) + national_id[-4:]


def _source(provider: dict, recorded: str | None, today: date, stale_after_days: int) -> dict:
    record_updated = provider.get("last_updated")
    updated = parse_date(record_updated)
    stale = bool(updated and (today - updated).days > stale_after_days)
    return {
        "provider_id": provider["provider_id"],
        "provider": provider["short_name"],
        "recorded": recorded or record_updated,
        "record_updated": record_updated,
        "stale": stale,
    }


def _key(name: str) -> str:
    return " ".join(name.lower().split())


def build_summary(national_id: str, provider_results: list[dict], today: date, stale_after_days: int) -> dict:
    ok = [p for p in provider_results if p["status"] == "ok"]
    unavailable = [p for p in provider_results if p["status"] == "unavailable"]

    identity = None
    identity_mismatch = []
    if ok:
        first = ok[0]["record"]["patient"]
        identity = {
            "full_name": first.get("full_name"),
            "date_of_birth": first.get("date_of_birth"),
            "age": age_on(first.get("date_of_birth"), today),
            "sex": first.get("sex"),
            "national_id_masked": mask_id(national_id),
            "blood_type": None,
        }
        for provider in ok:
            patient = provider["record"]["patient"]
            for field in ("full_name", "date_of_birth", "sex"):
                if patient.get(field) != first.get(field):
                    identity_mismatch.append(
                        {"field": field, "provider": provider["short_name"], "value": patient.get(field)}
                    )
            if patient.get("blood_type") and not identity["blood_type"]:
                identity["blood_type"] = {
                    "value": patient["blood_type"],
                    "provider": provider["short_name"],
                }

    allergies: dict[str, dict] = {}
    medications: dict[str, dict] = {}
    conditions: dict[str, dict] = {}
    procedures: dict[str, dict] = {}

    for provider in ok:
        record = provider["record"]
        for item in record.get("allergies", []):
            src = _source(provider, item.get("recorded"), today, stale_after_days)
            entry = allergies.setdefault(
                _key(item["substance"]),
                {
                    "substance": item["substance"],
                    "reaction": item.get("reaction"),
                    "severity": item.get("severity", "unknown"),
                    "sources": [],
                },
            )
            entry["sources"].append(src)

        for item in record.get("medications", []):
            if item.get("status", "active") != "active":
                continue
            src = _source(provider, item.get("recorded"), today, stale_after_days)
            med_class = item.get("class", "other")
            entry = medications.setdefault(
                _key(item["name"]),
                {
                    "name": item["name"],
                    "class": med_class,
                    "class_label": MEDICATION_CLASS_LABELS.get(med_class, ""),
                    "high_risk": med_class in HIGH_RISK_CLASSES,
                    "variants": [],
                },
            )
            entry["variants"].append({"dose": item.get("dose", ""), **src})

        for item in record.get("conditions", []):
            src = _source(provider, None, today, stale_after_days)
            entry = conditions.setdefault(
                _key(item["name"]),
                {"name": item["name"], "since": item.get("since"), "sources": []},
            )
            entry["sources"].append(src)

        for kind, items in (("procedure", record.get("procedures", [])), ("device", record.get("devices", []))):
            for item in items:
                src = _source(provider, item.get("date"), today, stale_after_days)
                entry = procedures.setdefault(
                    _key(item["name"]),
                    {
                        "name": item["name"],
                        "kind": kind,
                        "device_type": item.get("kind"),
                        "date": item.get("date"),
                        "sources": [],
                    },
                )
                entry["sources"].append(src)

    meds = []
    for entry in medications.values():
        doses = {_key(v["dose"]) for v in entry["variants"]}
        entry["conflict"] = len(doses) > 1
        entry["dose"] = entry["variants"][0]["dose"] if not entry["conflict"] else None
        entry["sources"] = entry["variants"]
        meds.append(entry)
    meds.sort(key=lambda m: (CLASS_PRIORITY.get(m["class"], 99), m["name"]))

    any_stale = any(
        s["stale"]
        for group in (allergies.values(), conditions.values(), procedures.values(), meds)
        for item in group
        for s in item["sources"]
    )

    return {
        "found": bool(ok),
        "identity": identity,
        "identity_mismatch": identity_mismatch,
        "allergies": sorted(allergies.values(), key=lambda a: a["severity"] != "severe"),
        "medications": meds,
        "conditions": list(conditions.values()),
        "procedures": list(procedures.values()),
        "completeness": {
            "complete": not unavailable,
            "unavailable": [p["short_name"] for p in unavailable],
            "has_stale": any_stale,
        },
    }


def provider_status(provider_results: list[dict]) -> list[dict]:
    """What the screen shows about each provider. The raw record is not kept."""
    return [
        {
            "provider_id": p["provider_id"],
            "provider": p["short_name"],
            "status": p["status"],
            "message": p["message"],
            "last_updated": p.get("last_updated"),
        }
        for p in provider_results
    ]
