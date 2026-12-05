from pathlib import Path

from flask import Flask, send_from_directory

from app import db
from app.config import load_settings
from app.providers import default_providers

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(settings=None, providers=None) -> Flask:
    settings = settings or load_settings()
    app = Flask(__name__, static_folder=None)
    app.config["SETTINGS"] = settings
    app.config["PROVIDERS"] = providers or default_providers(settings.slow_provider_seconds)
    app.json.sort_keys = False

    from app.routes import common, hospital, paramedic, supervisor

    for module in (common, paramedic, hospital, supervisor):
        app.register_blueprint(module.bp)

    app.teardown_appcontext(db.close_db)
    with app.app_context():
        db.init_db()

    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.get("/<path:filename>")
    def web_files(filename):
        return send_from_directory(WEB_DIR, filename)

    @app.after_request
    def no_store(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return app
