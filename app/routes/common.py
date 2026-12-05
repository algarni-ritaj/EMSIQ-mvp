from flask import Blueprint, current_app, g, jsonify, request

from app.auth import DEMO_USERS, issue_token, require_role
from app.services import catalog

bp = Blueprint("common", __name__, url_prefix="/api")


@bp.get("/health")
def health():
    settings = current_app.config["SETTINGS"]
    return jsonify(status="ok", ai_mode=settings.ai_mode, data="synthetic")


@bp.get("/auth/users")
def demo_users():
    return jsonify(users=list(DEMO_USERS.values()))


@bp.post("/auth/login")
def login():
    user_id = (request.get_json(silent=True) or {}).get("user_id")
    user = DEMO_USERS.get(user_id)
    if user is None:
        return jsonify(error="Unknown demo user."), 400
    return jsonify(token=issue_token(user_id), user=user)


@bp.get("/auth/me")
@require_role()
def me():
    return jsonify(user=g.user)


@bp.get("/meta")
@require_role()
def meta():
    return jsonify(
        access_reasons=catalog.ACCESS_REASONS,
        complaints=catalog.COMPLAINTS,
        drugs=catalog.EMS_DRUGS,
        procedures=catalog.PROCEDURES,
        hospitals=catalog.HOSPITALS,
        demo_patients=catalog.DEMO_PATIENTS,
        ai_mode=current_app.config["SETTINGS"].ai_mode,
    )
