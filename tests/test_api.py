import sqlite3

from tests.conftest import login


def test_reason_is_required(client, paramedic):
    response = client.post("/api/cases", json={"national_id": "1000000001"}, headers=paramedic)
    assert response.status_code == 400


def test_id_format_is_checked(client, paramedic):
    response = client.post("/api/cases", json={"national_id": "123", "reason": "unconscious"}, headers=paramedic)
    assert response.status_code == 400


def test_records_stay_hidden_until_identity_is_confirmed(client, start_case):
    case = start_case(confirm=False)
    assert case["status"] == "verify"
    assert "summary" not in case
    assert case["identity"]["full_name"] == "Saleh Al-Amri"


def test_rejecting_the_match_discards_records(client, paramedic, start_case):
    case = start_case(confirm=False)
    case = client.post(f"/api/cases/{case['id']}/confirm", json={"confirmed": False}, headers=paramedic).get_json()[
        "case"
    ]
    assert case["identified"] is False
    assert case["summary"] is None
    assert case["providers"] == []


def test_full_flow_to_handover_and_close(client, paramedic, start_case):
    case = start_case()
    cid = case["id"]
    client.put(f"/api/cases/{cid}/assessment", json={"complaints": ["fall"]}, headers=paramedic)
    case = client.post(
        f"/api/cases/{cid}/vitals", json={"gcs": 11, "sbp": 96, "hr": 62, "avpu": "V"}, headers=paramedic
    ).get_json()["case"]
    assert any(a["id"] == "anticoag-warfarin" and a["severity"] == "critical" for a in case["alerts"])

    # A matching allergy blocks recording until the paramedic reviews it.
    blocked = client.post(
        f"/api/cases/{cid}/interventions", json={"kind": "drug", "item_id": "morphine"}, headers=paramedic
    )
    assert blocked.status_code == 409
    given = client.post(
        f"/api/cases/{cid}/interventions",
        json={"kind": "drug", "item_id": "morphine", "dose": "2.5 mg", "reviewed_alert_ids": ["allergy-exact"]},
        headers=paramedic,
    ).get_json()["case"]
    assert given["interventions"][0]["override"] is True

    sent = client.post(
        f"/api/cases/{cid}/handover", json={"hospital_id": "central", "eta_minutes": 10}, headers=paramedic
    )
    assert sent.status_code == 201
    assert sent.get_json()["case"]["status"] == "handed_over"

    locked = client.post(f"/api/cases/{cid}/vitals", json={"hr": 80}, headers=paramedic)
    assert locked.status_code == 409

    closed = client.post(f"/api/cases/{cid}/close", headers=paramedic).get_json()["case"]
    assert closed["status"] == "closed"
    assert "summary" not in closed
    assert "ended" in closed["message"]


def test_vitals_are_validated(client, paramedic, start_case):
    case = start_case()
    response = client.post(f"/api/cases/{case['id']}/vitals", json={"spo2": 140}, headers=paramedic)
    assert response.status_code == 400
    assert "SpO2" in response.get_json()["error"]


def test_paramedic_cannot_open_another_crews_case(client, start_case):
    case = start_case()
    other = login(client, "paramedic-2")
    assert client.get(f"/api/cases/{case['id']}", headers=other).status_code == 404


def test_roles_are_enforced(client, start_case):
    case = start_case()
    hospital = login(client, "ed-central")
    assert client.get(f"/api/cases/{case['id']}", headers=hospital).status_code == 403
    assert client.get("/api/review/audit", headers=hospital).status_code == 403
    assert client.get("/api/cases").status_code == 401


def test_hospital_sees_only_its_own_handovers(client, paramedic, start_case):
    case = start_case()
    client.post(f"/api/cases/{case['id']}/handover", json={"hospital_id": "central"}, headers=paramedic)
    central = login(client, "ed-central")
    north = login(client, "ed-north")
    assert len(client.get("/api/handovers", headers=central).get_json()["handovers"]) == 1
    assert client.get("/api/handovers", headers=north).get_json()["handovers"] == []

    handover_id = client.get("/api/handovers", headers=central).get_json()["handovers"][0]["id"]
    received = client.post(f"/api/handovers/{handover_id}/receive", headers=central).get_json()["handover"]
    assert received["received_at"]
    case = client.get(f"/api/cases/{case['id']}", headers=paramedic).get_json()["case"]
    assert case["handover"]["received_at"]


def test_every_lookup_is_audited_with_its_reason(client, start_case):
    case = start_case(reason="cannot_communicate")
    supervisor = login(client, "supervisor-1")
    entries = client.get("/api/review/audit", headers=supervisor).get_json()["entries"]
    lookup = next(e for e in entries if e["action"] == "record_lookup")
    assert lookup["case_id"] == case["id"]
    assert lookup["detail"]["reason"] == "cannot_communicate"
    assert lookup["patient_ref"].endswith("0001") and lookup["patient_ref"] != "1000000001"


def test_supervisor_can_save_a_review(client, start_case):
    case = start_case()
    supervisor = login(client, "supervisor-1")
    saved = client.post(
        f"/api/review/cases/{case['id']}", json={"outcome": "appropriate", "note": "ok"}, headers=supervisor
    ).get_json()["review"]
    assert saved["outcome"] == "appropriate"
    listed = client.get("/api/review/cases", headers=supervisor).get_json()["cases"]
    assert listed[0]["review"]["outcome"] == "appropriate"


def test_raw_record_fields_are_never_stored(app, start_case):
    start_case()
    db = sqlite3.connect(app.config["SETTINGS"].database_path)
    stored = " ".join(row[0] for row in db.execute("SELECT state FROM cases"))
    for field in ("address", "employer", "lab_results", "Cholesterol"):
        assert field not in stored


def test_unidentified_patient_flow(client, paramedic):
    case = client.post(
        "/api/cases", json={"unidentified": True, "reason": "unconscious"}, headers=paramedic
    ).get_json()["case"]
    assert case["status"] == "active"
    case = client.put(
        f"/api/cases/{case['id']}/assessment", json={"estimate": {"age": "40", "sex": "female"}}, headers=paramedic
    ).get_json()["case"]
    assert case["estimate"] == {"age": 40, "sex": "female"}
    handover = client.get(f"/api/cases/{case['id']}/handover", headers=paramedic).get_json()["handover"]
    assert handover["history"] == {"available": False}
    assert handover["patient"]["age_estimated"] is True


def test_care_can_start_before_any_record_lookup(client, paramedic):
    response = client.post("/api/cases", json={"unidentified": True}, headers=paramedic)
    assert response.status_code == 201


def test_records_can_be_found_later_in_the_case(client, paramedic):
    case = client.post("/api/cases", json={"unidentified": True}, headers=paramedic).get_json()["case"]
    client.post(f"/api/cases/{case['id']}/vitals", json={"hr": 110}, headers=paramedic)
    no_reason = client.post(f"/api/cases/{case['id']}/lookup", json={"national_id": "1000000001"}, headers=paramedic)
    assert no_reason.status_code == 400
    found = client.post(
        f"/api/cases/{case['id']}/lookup",
        json={"national_id": "1000000001", "reason": "unconscious"},
        headers=paramedic,
    ).get_json()["case"]
    assert found["status"] == "verify"
    confirmed = client.post(f"/api/cases/{case['id']}/confirm", json={"confirmed": True}, headers=paramedic)
    body = confirmed.get_json()["case"]
    assert body["identified"] is True
    assert body["vitals"][0]["hr"] == 110


def test_uncertain_identity_match_is_blocked(client, paramedic, start_case):
    case = start_case("1000000005", confirm=False)
    assert case["identity_mismatch"]
    blocked = client.post(f"/api/cases/{case['id']}/confirm", json={"confirmed": True}, headers=paramedic)
    assert blocked.status_code == 409
    allowed = client.post(f"/api/cases/{case['id']}/confirm", json={"confirmed": False}, headers=paramedic)
    assert allowed.get_json()["case"]["summary"] is None


def test_supervisor_sees_time_to_history(client, start_case):
    case = start_case()
    supervisor = login(client, "supervisor-1")
    detail = client.get(f"/api/review/cases/{case['id']}", headers=supervisor).get_json()["case"]
    assert detail["time_to_history_s"] is not None
    assert detail["lookup_ms"] >= 0
