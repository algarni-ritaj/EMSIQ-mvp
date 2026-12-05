"""Asks every participating provider at the same time, with one deadline."""

import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from app.providers import ProviderUnavailable


def fetch_from_providers(national_id: str, providers: list, timeout_seconds: float) -> list[dict]:
    pool = ThreadPoolExecutor(max_workers=max(1, len(providers)))
    futures = {provider.id: pool.submit(provider.fetch, national_id) for provider in providers}
    deadline = time.monotonic() + timeout_seconds
    results = []
    for provider in providers:
        result = {
            "provider_id": provider.id,
            "provider_name": provider.name,
            "short_name": provider.short_name,
        }
        try:
            remaining = max(0.0, deadline - time.monotonic())
            record = futures[provider.id].result(timeout=remaining)
        except FutureTimeout:
            result.update(
                status="unavailable",
                message=f"No response within {timeout_seconds:g} seconds",
                record=None,
            )
        except ProviderUnavailable as exc:
            result.update(status="unavailable", message=str(exc), record=None)
        else:
            if record is None:
                result.update(status="not_found", message="No record for this ID", record=None)
            else:
                result.update(
                    status="ok",
                    message="Record received",
                    record=record,
                    last_updated=record.get("last_updated"),
                )
        results.append(result)
    pool.shutdown(wait=False, cancel_futures=True)
    return results
