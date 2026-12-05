import json
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


class ProviderUnavailable(Exception):
    pass


class SimulatedProvider:
    """Stands in for a participating provider's record system.

    Each fixture can mark a patient as "offline" (connection fails) or "slow"
    (answers after the timeout), so the demo can show unavailable records.
    """

    def __init__(self, fixture_path: Path, slow_seconds: float):
        data = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.id = data["provider"]["id"]
        self.name = data["provider"]["name"]
        self.short_name = data["provider"]["short_name"]
        self.simulate = data.get("simulate", {})
        self.records = data["records"]
        self.slow_seconds = slow_seconds

    def fetch(self, national_id: str) -> dict | None:
        mode = self.simulate.get(national_id, "online")
        if mode == "offline":
            raise ProviderUnavailable("Provider system did not respond (simulated outage)")
        if mode == "slow":
            time.sleep(self.slow_seconds)
        return self.records.get(national_id)


def default_providers(slow_seconds: float) -> list[SimulatedProvider]:
    return [
        SimulatedProvider(DATA_DIR / "ngha.json", slow_seconds),
        SimulatedProvider(DATA_DIR / "moh.json", slow_seconds),
    ]
