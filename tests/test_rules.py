from datetime import date

from app.providers import default_providers
from app.services.catalog import drug_by_id
from app.services.merge import build_summary
from app.services.news2 import news2
from app.services.retrieval import fetch_from_providers
from app.services.rules import compute_alerts, medication_check


def summary(national_id):
    results = fetch_from_providers(national_id, default_providers(1.5), 1.0)
    return build_summary(national_id, results, date(2026, 12, 5), 365)


def ids(alerts):
    return {a["id"]: a["severity"] for a in alerts}


def test_news2_scores_known_example():
    v = {"rr": 22, "spo2": 94, "on_oxygen": False, "sbp": 96, "hr": 62, "avpu": "V", "temp": 36.4}
    result = news2(v)
    assert result["score"] == 8
    assert result["risk"] == "high"
    assert result["complete"] is True


def test_news2_normal_adult_is_zero():
    v = {"rr": 16, "spo2": 98, "on_oxygen": False, "sbp": 125, "hr": 72, "avpu": "A", "temp": 36.8}
    assert news2(v)["score"] == 0


def test_blood_thinner_with_fall_is_critical():
    alerts = ids(compute_alerts(summary("1000000001"), ["fall"], None))
    assert alerts["anticoag-warfarin"] == "critical"


def test_blood_thinner_without_trigger_is_only_a_note():
    alerts = ids(compute_alerts(summary("1000000001"), [], None))
    assert alerts["anticoag-warfarin"] == "info"


def test_reduced_consciousness_triggers_bleeding_alert():
    alerts = ids(compute_alerts(summary("1000000001"), [], {"gcs": 12}))
    assert alerts["anticoag-warfarin"] == "critical"


def test_airway_and_low_bp_alerts():
    alerts = ids(compute_alerts(None, [], {"gcs": 7, "sbp": 80}))
    assert alerts["airway"] == "critical"
    assert alerts["low-bp"] == "critical"


def test_low_glucose_mentions_insulin():
    alerts = compute_alerts(summary("1000000002"), ["collapse"], {"glucose": 2.6})
    hypo = next(a for a in alerts if a["id"] == "hypoglycaemia")
    assert hypo["severity"] == "critical"
    assert any("Insulin" in e["text"] for e in hypo["evidence"])


def test_icd_and_sildenafil_with_chest_pain():
    alerts = ids(compute_alerts(summary("1000000003"), ["chest_pain"], None))
    assert alerts["device-icd"] == "info"
    assert alerts["pde5-sildenafil"] == "warning"


def test_every_alert_names_a_protocol_and_evidence():
    for alert in compute_alerts(summary("1000000001"), ["fall"], {"gcs": 7, "sbp": 80, "glucose": 2}):
        assert alert["protocol"].startswith("PLACEHOLDER")
        assert alert["evidence"]
        assert alert["consider"]


def test_exact_allergy_is_critical():
    alerts = ids(medication_check(drug_by_id("aspirin"), summary("1000000003"), [], None, []))
    assert alerts["allergy-exact"] == "critical"


def test_related_opioid_allergy_is_a_warning():
    alerts = ids(medication_check(drug_by_id("fentanyl"), summary("1000000001"), [], None, []))
    assert alerts["allergy-related-morphine"] == "warning"


def test_related_severe_allergy_is_critical():
    alerts = ids(medication_check(drug_by_id("ceftriaxone"), summary("1000000004"), [], None, []))
    assert alerts["allergy-related-penicillin"] == "critical"
    assert alerts["records-incomplete"] == "info"


def test_gtn_with_sildenafil_is_critical():
    alerts = ids(medication_check(drug_by_id("gtn"), summary("1000000003"), ["chest_pain"], None, []))
    assert alerts["nitrate-pde5"] == "critical"


def test_nsaid_with_warfarin_and_kidney_disease():
    alerts = ids(medication_check(drug_by_id("ibuprofen"), summary("1000000001"), [], None, []))
    assert alerts["bleeding-interaction"] == "warning"
    assert alerts["nsaid-kidney"] == "warning"


def test_no_history_means_allergies_unknown():
    alerts = ids(medication_check(drug_by_id("paracetamol"), None, [], None, []))
    assert alerts == {"no-history": "info"}


def test_alert_wording_never_orders():
    words = ("give ", "administer", "must ")
    alerts = compute_alerts(summary("1000000001"), ["fall"], {"gcs": 7, "sbp": 80, "glucose": 2, "spo2": 85})
    for alert in alerts:
        assert not any(w in alert["consider"].lower() for w in words)


def test_conflicting_dose_of_high_risk_medicine_asks_for_confirmation():
    alerts = ids(compute_alerts(summary("1000000001"), [], None))
    assert alerts["conflict-warfarin"] == "warning"


def test_bleeding_alert_matches_slide_wording():
    alert = next(a for a in compute_alerts(summary("1000000001"), ["fall"], None) if a["id"] == "anticoag-warfarin")
    assert alert["title"] == "Potential bleeding risk"
    assert "confirm current medication status" in alert["consider"]
