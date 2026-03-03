import json
import time
from pathlib import Path
from typing import Dict, Optional, Any
from datetime import datetime, timedelta

CACHE_FILE = Path("backend/app/data/cache/ddi_cache.json")
CACHE_TTL_HOURS = 24  # Cache DDI data for 24 hours


class DDICache:
    """
    Simple file-based cache for DDI pair results.
    Key format: "DRUG_A_NORMALIZED+DRUG_B_NORMALIZED"
    Stores interaction results with timestamps for TTL validation.
    """

    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._load_from_disk()

    def _load_from_disk(self):
        """Load cache from file if it exists."""
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except Exception as e:
                print(f"⚠️  Failed to load DDI cache from disk: {e}")
                self._cache = {}
        else:
            # Ensure directory exists
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            self._cache = {}

    def _save_to_disk(self):
        """Persist cache to disk."""
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2, default=str)
        except Exception as e:
            print(f"⚠️  Failed to save DDI cache to disk: {e}")

    def _normalize_key(self, drug_a: str, drug_b: str) -> str:
        """Create cache key from drug pair (order-independent)."""
        names = sorted([drug_a.upper().strip(), drug_b.upper().strip()])
        return "+".join(names)

    def _is_expired(self, timestamp: str) -> bool:
        """Check if cache entry has exceeded TTL."""
        try:
            cached_time = datetime.fromisoformat(timestamp)
            return datetime.utcnow() - cached_time > timedelta(hours=CACHE_TTL_HOURS)
        except Exception:
            return True

    def get(self, drug_a: str, drug_b: str) -> Optional[Dict]:
        """
        Retrieve cached DDI result if valid (not expired).
        Returns None if not cached or expired.
        """
        key = self._normalize_key(drug_a, drug_b)

        if key not in self._cache:
            return None

        entry = self._cache[key]

        # Check expiration
        if self._is_expired(entry.get("timestamp", "")):
            del self._cache[key]
            self._save_to_disk()
            return None

        return entry.get("data")

    def is_cached(self, drug_a: str, drug_b: str) -> bool:
        """
        Check if a drug pair result is in the cache (and not expired).
        Returns True if cached, False otherwise.
        """
        key = self._normalize_key(drug_a, drug_b)
        
        if key not in self._cache:
            return False
        
        # Check expiration
        if self._is_expired(self._cache[key].get("timestamp", "")):
            del self._cache[key]
            self._save_to_disk()
            return False
        
        return True

    def set(self, drug_a: str, drug_b: str, data: Optional[Dict]):
        """
        Store DDI result (including None results for negative caching).
        """
        key = self._normalize_key(drug_a, drug_b)

        self._cache[key] = {
            "timestamp": datetime.utcnow().isoformat(),
            "data": data
        }

        self._save_to_disk()

    def clear(self):
        """Clear all cached entries."""
        self._cache = {}
        if CACHE_FILE.exists():
            CACHE_FILE.unlink()

    def get_stats(self) -> Dict:
        """Return cache statistics."""
        return {
            "total_entries": len(self._cache),
            "cache_file": str(CACHE_FILE),
            "ttl_hours": CACHE_TTL_HOURS
        }


# Singleton instance
ddi_cache = DDICache()
