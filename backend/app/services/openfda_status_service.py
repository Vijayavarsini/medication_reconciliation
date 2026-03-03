from datetime import datetime, timedelta
import time
import requests
from backend.app.config import OPENFDA_API_KEY


class OpenFDAStatusService:
    def __init__(self, ttl_seconds: int = 60) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._cached_at: datetime | None = None
        self._cached_status: dict | None = None

    def _is_cache_valid(self) -> bool:
        if not self._cached_at or not self._cached_status:
            return False
        return datetime.utcnow() - self._cached_at < self._ttl

    def _fetch_status(self) -> dict:
        start = time.perf_counter()
        status = "down"
        latency_ms = None

        try:
            params = {
                "search": "openfda.generic_name:ibuprofen",
                "limit": 1,
            }
            if OPENFDA_API_KEY:
                params["api_key"] = OPENFDA_API_KEY

            response = requests.get(
                "https://api.fda.gov/drug/label.json",
                params=params,
                timeout=3,
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            if response.ok:
                status = "up"
        except Exception:
            latency_ms = int((time.perf_counter() - start) * 1000)
            status = "down"

        return {
            "status": status,
            "latency_ms": latency_ms,
            "checked_at": datetime.utcnow(),
        }

    def get_status(self) -> dict:
        if self._is_cache_valid():
            return self._cached_status

        self._cached_status = self._fetch_status()
        self._cached_at = datetime.utcnow()
        return self._cached_status


openfda_status_service = OpenFDAStatusService()
