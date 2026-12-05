import json
from datetime import date

from app.providers import default_providers
from app.services.merge import build_summary
from app.services.retrieval import fetch_from_providers

TODAY = date(2026, 12, 5)


def summary_for(national_id, timeout=1.0):
    results = fetch_from_providers(national_id, default_providers(1.5), timeout)
    return results, build_summary(national_id, results, TODAY, 365)


def test_both_providers_answer_and_records_are_merged():
    results, summary = summary_for("1000000001")
    assert [r["status"] for r in results] == ["ok", "ok"]
    assert summary["identity"]["age"] == 78
    assert [a["substance"] for a in summary["allergies"]] == ["Morphine"]
    assert summary["completeness"]["complete"] is True


def test_dose_conflict_is_shown_not_resolved():
    _, summary = summary_for("1000000001")
    warfarin = next(m for m in summary["medications"] if m["name"] == "Warfarin")
    assert warfarin["conflict"] is True
    assert warfarin["dose"] is None
    assert {v["provider"] for v in warfarin["variants"]} == {"NGHA", "MOH"}


def test_blood_thinners_are_listed_first():
    _, summary = summary_for("1000000001")
    assert summary["medications"][0]["name"] == "Warfarin"


def test_only_emergency_fields_are_kept():
    _, summary = summary_for("1000000001")
    text = json.dumps(summary)
    for field in ("address", "employer", "lab_results", "social_history", "Cholesterol"):
        assert field not in text


def test_offline_provider_is_reported_and_old_records_are_flagged():
    results, summary = summary_for("1000000004")
    statuses = {r["provider_id"]: r["status"] for r in results}
    assert statuses == {"ngha": "unavailable", "moh": "ok"}
    assert summary["completeness"]["unavailable"] == ["NGHA"]
    assert summary["completeness"]["has_stale"] is True
    assert summary["allergies"][0]["sources"][0]["stale"] is True


def test_slow_provider_times_out(monkeypatch):
    providers = default_providers(slow_seconds=1.0)
    providers[1].simulate["1000000002"] = "slow"
    results = fetch_from_providers("1000000002", providers, timeout_seconds=0.2)
    assert results[1]["status"] == "unavailable"
    assert "No response" in results[1]["message"]


def test_unknown_id_returns_no_records():
    results, summary = summary_for("1000000099")
    assert {r["status"] for r in results} == {"not_found"}
    assert summary["found"] is False


def test_identity_mismatch_is_detected():
    results = fetch_from_providers("1000000001", default_providers(1.5), 1.0)
    results[1]["record"] = json.loads(json.dumps(results[1]["record"]))
    results[1]["record"]["patient"]["date_of_birth"] = "1950-01-01"
    summary = build_summary("1000000001", results, TODAY, 365)
    assert summary["identity_mismatch"][0]["field"] == "date_of_birth"
