"""National Early Warning Score 2 (NEWS2), SpO2 scale 1."""


def _band(value, bands):
    for upper, points in bands:
        if value <= upper:
            return points
    return bands[-1][1]


def score_parts(v: dict) -> dict:
    parts = {}
    if v.get("rr") is not None:
        parts["rr"] = _band(v["rr"], [(8, 3), (11, 1), (20, 0), (24, 2), (999, 3)])
    if v.get("spo2") is not None:
        parts["spo2"] = _band(v["spo2"], [(91, 3), (93, 2), (95, 1), (100, 0)])
    if v.get("on_oxygen") is not None:
        parts["on_oxygen"] = 2 if v["on_oxygen"] else 0
    if v.get("sbp") is not None:
        parts["sbp"] = _band(v["sbp"], [(90, 3), (100, 2), (110, 1), (219, 0), (999, 3)])
    if v.get("hr") is not None:
        parts["hr"] = _band(v["hr"], [(40, 3), (50, 1), (90, 0), (110, 1), (130, 2), (999, 3)])
    if v.get("avpu"):
        parts["avpu"] = 0 if v["avpu"] == "A" else 3
    if v.get("temp") is not None:
        parts["temp"] = _band(v["temp"], [(35.0, 3), (36.0, 1), (38.0, 0), (39.0, 1), (99, 2)])
    return parts


REQUIRED = ["rr", "spo2", "on_oxygen", "sbp", "hr", "avpu", "temp"]


def news2(v: dict | None) -> dict | None:
    if not v:
        return None
    parts = score_parts(v)
    if not parts:
        return None
    score = sum(parts.values())
    missing = [k for k in REQUIRED if k not in parts]
    single_red = any(points == 3 for points in parts.values())
    if score >= 7:
        risk = "high"
    elif score >= 5:
        risk = "medium"
    elif single_red:
        risk = "low-medium"
    else:
        risk = "low"
    return {
        "score": score,
        "risk": risk,
        "parts": parts,
        "missing": missing,
        "complete": not missing,
        "single_red": single_red,
    }
