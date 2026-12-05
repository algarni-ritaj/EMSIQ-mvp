import os
from dataclasses import dataclass, replace
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_path: str
    provider_timeout_seconds: float
    slow_provider_seconds: float
    stale_after_days: int
    ai_mode: str
    openai_api_key: str
    openai_model: str
    secret_key: str


def load_settings(**overrides) -> Settings:
    api_key = os.getenv("OPENAI_API_KEY", "")
    settings = Settings(
        database_path=os.getenv("EMS_DB_PATH", str(BASE_DIR / "instance" / "ems_link.db")),
        provider_timeout_seconds=float(os.getenv("EMS_PROVIDER_TIMEOUT", "2.5")),
        slow_provider_seconds=float(os.getenv("EMS_SLOW_PROVIDER_SECONDS", "4")),
        stale_after_days=int(os.getenv("EMS_STALE_AFTER_DAYS", "365")),
        ai_mode=os.getenv("EMS_AI_MODE", "openai" if api_key else "off"),
        openai_api_key=api_key,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        secret_key=os.getenv("EMS_SECRET_KEY", "local-demo-only-change-me"),
    )
    return replace(settings, **overrides)


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
