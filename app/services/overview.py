"""One short clinical overview combining history and the latest assessment."""

from app.services import ai, fact_guard
from app.services.catalog import complaint_label
from app.services.news2 import news2


def _vitals_phrase(v: dict) -> str:
    parts = []
    if v.get("gcs") is not None:
        parts.append(f"GCS {v['gcs']}")
    elif v.get("avpu"):
        parts.append(f"AVPU {v['avpu']}")
    if v.get("sbp") is not None:
        bp = f"BP {v['sbp']}/{v['dbp']}" if v.get("dbp") is not None else f"systolic BP {v['sbp']}"
        parts.append(bp)
    if v.get("hr") is not None:
        parts.append(f"HR {v['hr']}")
    if v.get("spo2") is not None:
        parts.append(f"SpO2 {v['spo2']}%")
    if v.get("glucose") is not None:
        parts.append(f"glucose {v['glucose']} mmol/L")
    return ", ".join(parts)


def template_overview(state: dict) -> tuple[str, list[str]]:
    summary = state.get("summary")
    identity = (summary or {}).get("identity")
    sentences = []
    required = []

    if identity:
        sentences.append(f"{identity['age']}-year-old {identity['sex']}.")
    else:
        estimate = state.get("estimate") or {}
        who = "Unidentified patient"
        if estimate.get("age") or estimate.get("sex"):
            bits = [f"about {estimate['age']} years" if estimate.get("age") else "", estimate.get("sex") or ""]
            who += ", " + ", ".join(b for b in bits if b)
        sentences.append(who + ".")

    if state.get("complaints"):
        labels = ", ".join(complaint_label(c) for c in state["complaints"]).lower()
        sentences.append(labels[0].upper() + labels[1:] + ".")

    vitals = state["vitals"][-1] if state.get("vitals") else None
    if vitals:
        phrase = _vitals_phrase(vitals)
        if phrase:
            sentences.append(phrase[0].upper() + phrase[1:] + ".")
        score = news2(vitals)
        if score:
            sentences.append(f"NEWS2 {score['score']}.")

    if summary and summary.get("found"):
        thinners = [m["name"] for m in summary["medications"] if m["class"] in ("anticoagulant", "antiplatelet")]
        if thinners:
            sentences.append(f"Takes {', '.join(thinners)} (blood thinner).")
            required += thinners
        allergies = [a["substance"] for a in summary["allergies"]]
        if allergies:
            sentences.append(f"Allergy: {', '.join(allergies)}.")
            required += allergies
        else:
            sentences.append("No allergies in available records.")
    else:
        sentences.append("No medical history available.")

    return " ".join(sentences), required


def build_overview(settings, state: dict) -> dict:
    text, required = template_overview(state)
    result = {"text": text, "method": "template", "guard_problems": []}
    candidate = ai.reword(settings, text)
    if candidate is None:
        return result
    names = [m["name"] for m in ((state.get("summary") or {}).get("medications") or [])]
    problems = fact_guard.check(candidate, text, required, fact_guard.drug_lexicon(names))
    if problems:
        result["guard_problems"] = problems
        return result
    return {"text": candidate, "method": "ai", "guard_problems": []}
