"""
Drug Knowledge Service — OpenFDA label lookups with aggressive caching.

KEY PERFORMANCE FEATURES:
- In-memory + disk cache with 24h TTL
- Async batch prefetch via ``batch_prefetch_async()``
- Sync interface preserved for backward compatibility
- Single disk-write on batch completion (not per drug)
"""

import asyncio
import json
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

from backend.app.config import OPENFDA_API_KEY

logger = logging.getLogger(__name__)

OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"
CACHE_PATH = Path("backend/app/data/cache/openfda_label_cache.json")
CACHE_TTL_HOURS = 24
REQUEST_TIMEOUT_SECONDS = 6


class DrugKnowledgeService:

    """
    Uses OpenFDA label data to determine warnings and interactions.
    Responses are cached in memory and on disk to reduce rate limits.
    """

    def __init__(self):
        self._label_cache: Dict[str, Dict] = {}
        self._load_cache()

    # ── Cache I/O ──────────────────────────────────────────────────


    def _load_cache(self) -> None:
        if not CACHE_PATH.exists():
            return
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as file_handle:
                cached = json.load(file_handle)
                if isinstance(cached, dict):
                    self._label_cache.update(cached)
            logger.info(f"Loaded OpenFDA cache with {len(self._label_cache)} entries")
        except Exception:
            return


    def _save_cache(self) -> None:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as file_handle:
            json.dump(self._label_cache, file_handle, indent=2)


    def _is_cache_expired(self, timestamp: str) -> bool:
        try:
            created_at = datetime.fromisoformat(timestamp)
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) - created_at > timedelta(hours=CACHE_TTL_HOURS)
        except Exception:
            return True


    def _is_cached(self, normalized_name: str) -> bool:
        entry = self._label_cache.get(normalized_name)
        if not entry:
            return False
        return not self._is_cache_expired(entry.get("timestamp", ""))

    # ── Text helpers ───────────────────────────────────────────────


    def _normalize_query_text(self, raw_value: str) -> str:
        cleaned = (raw_value or "").strip().upper()
        cleaned = re.sub(r"\([^)]*\)", "", cleaned)
        cleaned = re.sub(r"\b(\d+\s*(MG|MCG|G|ML|IU))\b", " ", cleaned)
        cleaned = re.sub(r"\b(TAB|TABS|TABLET|TABLETS|CAP|CAPS|CAPSULE|CAPSULES|INJ|INJECTION|SYRUP|SOLUTION)\b", " ", cleaned)
        cleaned = re.sub(r"\b(BAG|BAGS|SYRINGE|SYRINGES)\b", " ", cleaned)
        cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned


    def _build_search_query(self, drug_name: str) -> str:
        term = drug_name.replace('"', "")
        return (
            f'openfda.generic_name:"{term}" OR '
            f'openfda.brand_name:"{term}" OR '
            f'openfda.substance_name:"{term}"'
        )


    def _coerce_list(self, value) -> List[str]:
        if not value:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()]

    # ── Sync fetch (backward compatible) ───────────────────────────

    def _fetch_openfda_payload(self, normalized_name: str) -> Tuple[Dict, str]:
        cache_entry = self._label_cache.get(normalized_name)
        if cache_entry and not self._is_cache_expired(cache_entry.get("timestamp", "")):
            return cache_entry.get("payload", {}), "cache"

        params = {
            "search": self._build_search_query(normalized_name),
            "limit": 1,
        }
        if OPENFDA_API_KEY:
            params["api_key"] = OPENFDA_API_KEY

        try:
            t0 = time.perf_counter()
            response = requests.get(
                OPENFDA_LABEL_URL,
                params=params,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            result = (payload.get("results") or [{}])[0]
            elapsed = time.perf_counter() - t0

            cache_payload = {
                "payload": result,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            self._label_cache[normalized_name] = cache_payload
            self._save_cache()
            logger.debug(f"  ⏱ OpenFDA fetch {normalized_name} → {elapsed:.3f}s (live)")
            return result, "live"
        except Exception:
            if cache_entry:
                return cache_entry.get("payload", {}), "stale-cache"
            return {}, "fallback"

    # ── Async fetch (new — for batch parallel prefetching) ─────────

    async def _fetch_openfda_payload_async(self, normalized_name: str) -> Tuple[Dict, str]:
        """Non-blocking fetch using httpx.  Falls back to sync if httpx unavailable."""
        cache_entry = self._label_cache.get(normalized_name)
        if cache_entry and not self._is_cache_expired(cache_entry.get("timestamp", "")):
            return cache_entry.get("payload", {}), "cache"

        params = {
            "search": self._build_search_query(normalized_name),
            "limit": 1,
        }
        if OPENFDA_API_KEY:
            params["api_key"] = OPENFDA_API_KEY

        try:
            import httpx
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
                t0 = time.perf_counter()
                response = await client.get(OPENFDA_LABEL_URL, params=params)
                response.raise_for_status()
                payload = response.json()
                result = (payload.get("results") or [{}])[0]
                elapsed = time.perf_counter() - t0

                cache_payload = {
                    "payload": result,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self._label_cache[normalized_name] = cache_payload
                logger.debug(f"  ⏱ OpenFDA async fetch {normalized_name} → {elapsed:.3f}s")
                return result, "live"
        except ImportError:
            # httpx not available — fallback to sync in thread
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, self._fetch_openfda_payload, normalized_name)
        except Exception:
            if cache_entry:
                return cache_entry.get("payload", {}), "stale-cache"
            return {}, "fallback"

    async def batch_prefetch_async(self, drug_names: List[str]) -> None:
        """
        Prefetch OpenFDA data for a list of drugs in parallel.

        Only fetches drugs that are not already cached.  Writes the
        disk cache once at the end (not per drug).
        """
        t0 = time.perf_counter()
        unique_names = list({self._normalize_query_text(d) for d in drug_names if d})
        uncached = [n for n in unique_names if n and not self._is_cached(n)]

        if not uncached:
            logger.info(f"  ⏱ OpenFDA batch prefetch: all {len(unique_names)} drugs cached")
            return

        # Fire all requests in parallel (with a semaphore to be polite)
        sem = asyncio.Semaphore(5)  # max 5 concurrent requests

        async def _fetch_with_sem(name):
            async with sem:
                return await self._fetch_openfda_payload_async(name)

        await asyncio.gather(*[_fetch_with_sem(n) for n in uncached], return_exceptions=True)

        # Single disk write
        self._save_cache()
        elapsed = time.perf_counter() - t0
        logger.info(
            f"  ⏱ OpenFDA batch prefetch: {len(uncached)} fetched, "
            f"{len(unique_names) - len(uncached)} cached → {elapsed:.3f}s"
        )

    # ── Public API (unchanged signatures) ──────────────────────────

    def get_label_sections(self, drug_name: str, allow_live_lookup: bool = True) -> Dict[str, List[str]]:
        normalized_name = self._normalize_query_text(drug_name)
        if not normalized_name:
            return {
                "boxed_warning": [],
                "warnings": [],
                "drug_interactions": [],
                "normalized_name": "",
                "source": "fallback",
            }

        if allow_live_lookup:
            payload, _source = self._fetch_openfda_payload(normalized_name)
        else:
            cache_entry = self._label_cache.get(normalized_name)
            if not cache_entry:
                return {
                    "boxed_warning": [],
                    "warnings": [],
                    "drug_interactions": [],
                    "normalized_name": normalized_name,
                    "source": "unavailable",
                }

            payload = cache_entry.get("payload", {})
            _source = "cache" if not self._is_cache_expired(cache_entry.get("timestamp", "")) else "stale-cache"

        return {
            "boxed_warning": self._coerce_list(payload.get("boxed_warning")),
            "warnings": self._coerce_list(payload.get("warnings")),
            "drug_interactions": self._coerce_list(payload.get("drug_interactions")),
            "normalized_name": normalized_name,
            "source": _source,
        }

    def get_medication_safety_profile(self, drug_name: str, allow_live_lookup: bool = True) -> Dict[str, List[str]]:
        return self.get_label_sections(drug_name, allow_live_lookup=allow_live_lookup)

    def get_warnings(self, drug_name: str) -> List[str]:
        sections = self.get_label_sections(drug_name)
        return sections.get("warnings", [])

    def get_interactions(self, drug_name: str) -> List[str]:
        sections = self.get_label_sections(drug_name)
        return sections.get("drug_interactions", [])

    def has_known_interactions(self, drug_name: str) -> bool:
        return bool(self.get_interactions(drug_name))

    def get_drug_profile(self, drug_name: str):
        normalized_name = self._normalize_query_text(drug_name)
        if not normalized_name:
            return {
                "ingredient": "",
                "pharmacologic_class": [],
                "mechanism_of_action": [],
                "source": "fallback",
            }
        payload, _source = self._fetch_openfda_payload(normalized_name)
        openfda = payload.get("openfda", {}) if isinstance(payload, dict) else {}

        generic_names = openfda.get("generic_name") or []
        pharmacologic_classes = openfda.get("pharm_class_epc") or []
        mechanisms = openfda.get("mechanism_of_action") or []

        return {
            "ingredient": (generic_names[0] if generic_names else normalized_name).upper(),
            "pharmacologic_class": pharmacologic_classes,
            "mechanism_of_action": mechanisms,
            "source": _source,
        }


# ✅ Singleton instance (important)
drug_knowledge_service = DrugKnowledgeService()