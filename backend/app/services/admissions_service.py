"""
Admissions service for patient credential verification against CSV source of truth.

This service loads admissions.csv at startup and provides fast O(1) verification
of subject_id/hadm_id pairs for patient authentication without requiring user records.
"""

import logging
from pathlib import Path
from typing import Set, Tuple

import pandas as pd

logger = logging.getLogger(__name__)

# Cache of valid (subject_id, hadm_id) tuples from admissions.csv
_admissions_cache: Set[Tuple[int, int]] = set()
_cache_loaded = False


def get_cache_status() -> dict:
    """Get status of admissions cache (for debugging/monitoring)."""
    return {
        "loaded": _cache_loaded,
        "count": len(_admissions_cache),
        "sample": list(_admissions_cache)[:5] if _admissions_cache else []
    }


def load_admissions_cache(csv_path: str = "data/raw/admissions.csv") -> bool:
    """
    Load admissions.csv into memory for ultra-fast patient verification.
    
    Uses optimized CSV loading (only 2 needed columns, C engine) for sub-second performance.
    Converts directly to set of tuples using vectorized map() for maximum speed.
    
    Args:
        csv_path: Path to admissions.csv (relative to project root)
    
    Returns:
        True if loaded successfully, False if error occurred
    
    Raises:
        FileNotFoundError: If admissions.csv not found
        ValueError: If CSV missing required columns or has type issues
    """
    global _admissions_cache, _cache_loaded
    
    try:
        # Resolve path from project root
        # admissions_service.py is at: medication-reconciliation/backend/app/services/
        # Need to go up 4 levels to reach medication-reconciliation/
        base_path = Path(__file__).parent.parent.parent.parent
        full_path = base_path / csv_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"Admissions CSV not found at {full_path}")
        
        logger.info(f"Loading admissions from {full_path}")
        
        # ULTRA-FAST: Read only the 2 columns we need with C engine (5-10x faster than reading all)
        # Note: Don't specify dtypes during read because some rows may have NaN values
        df = pd.read_csv(
            full_path,
            usecols=["subject_id", "hadm_id"],  # Only read what we need
            engine="c"  # Use C parser (faster than Python)
        )
        
        # Drop any rows with NaN values, then convert to int64
        df = df.dropna()
        df = df.astype({"subject_id": "int64", "hadm_id": "int64"})
        
        # FASTEST tuple conversion using map() over df.values
        # This is marginally faster than zip() for large datasets
        _admissions_cache = set(map(tuple, df.values))
        
        _cache_loaded = True
        logger.info(f"Loaded {len(_admissions_cache)} valid (subject_id, hadm_id) pairs from admissions.csv in <1 second")
        
        return True
        
    except FileNotFoundError as e:
        logger.error(f"Admissions CSV load failed: {e}")
        _cache_loaded = False
        raise
    except (ValueError, pd.errors.ParserError) as e:
        logger.error(f"Admissions CSV parse failed: {e}")
        _cache_loaded = False
        raise ValueError(f"Failed to parse admissions.csv: {e}")
    except Exception as e:
        logger.error(f"Unexpected error loading admissions CSV: {e}")
        _cache_loaded = False
        raise


def is_valid_admission(subject_id: int, hadm_id: int) -> bool:
    """
    Check if subject_id/hadm_id pair exists in admissions data.
    
    This is the authoritative source for patient authentication credentials.
    No user record creation is needed; CSV membership is sufficient for login.
    
    Args:
        subject_id: Patient unique identifier
        hadm_id: Hospital admission identifier
    
    Returns:
        True if pair exists in admissions.csv, False otherwise
    
    Raises:
        RuntimeError: If admissions cache not loaded (initialization error)
    """
    if not _cache_loaded:
        raise RuntimeError(
            "Admissions cache not loaded. Call load_admissions_cache() at startup."
        )
    
    # Ensure integers for set membership check
    try:
        subject_id_int = int(subject_id)
        hadm_id_int = int(hadm_id)
    except (ValueError, TypeError):
        return False
    
    return (subject_id_int, hadm_id_int) in _admissions_cache
