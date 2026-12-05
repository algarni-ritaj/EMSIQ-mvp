import pytest

from app import create_app
from app.config import load_settings


@pytest.fixture
def app(tmp_path):
    settings = load_settings(
        database_path=str(tmp_path / "test.db"),
        ai_mode="off",
        openai_api_key="",
        provider_timeout_seconds=1.0,
        slow_provider_seconds=1.5,
    )
    return create_app(settings)


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, user_id):
    token = client.post("/api/auth/login", json={"user_id": user_id}).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def paramedic(client):
    return login(client, "paramedic-1")


@pytest.fixture
def start_case(client, paramedic):
    def _start(national_id="1000000001", confirm=True, reason="unconscious"):
        response = client.post("/api/cases", json={"national_id": national_id, "reason": reason}, headers=paramedic)
        case = response.get_json()["case"]
        if confirm and case["status"] == "verify":
            case = client.post(
                f"/api/cases/{case['id']}/confirm", json={"confirmed": True}, headers=paramedic
            ).get_json()["case"]
        return case

    return _start
