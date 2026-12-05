"""Demo logins by role. Not real authentication."""

from functools import wraps

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, URLSafeSerializer

DEMO_USERS = {
    "paramedic-1": {
        "id": "paramedic-1",
        "name": "Paramedic R. Al-Otaibi",
        "role": "paramedic",
        "unit": "Ambulance A-12",
    },
    "paramedic-2": {
        "id": "paramedic-2",
        "name": "Paramedic M. Al-Ghamdi",
        "role": "paramedic",
        "unit": "Ambulance B-07",
    },
    "ed-central": {
        "id": "ed-central",
        "name": "ED charge nurse",
        "role": "hospital",
        "hospital_id": "central",
    },
    "ed-north": {
        "id": "ed-north",
        "name": "ED charge nurse",
        "role": "hospital",
        "hospital_id": "north",
    },
    "supervisor-1": {
        "id": "supervisor-1",
        "name": "EMS clinical supervisor",
        "role": "supervisor",
    },
}


def _serializer() -> URLSafeSerializer:
    return URLSafeSerializer(current_app.config["SETTINGS"].secret_key, salt="demo-login")


def issue_token(user_id: str) -> str:
    return _serializer().dumps({"user_id": user_id})


def current_user() -> dict | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        data = _serializer().loads(header.removeprefix("Bearer "))
    except BadSignature:
        return None
    return DEMO_USERS.get(data.get("user_id"))


def require_role(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return jsonify(error="Please sign in."), 401
            if roles and user["role"] not in roles:
                return jsonify(error="Your role cannot do this."), 403
            g.user = user
            return view(*args, **kwargs)

        return wrapper

    return decorator
