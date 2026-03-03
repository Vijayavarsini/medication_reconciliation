"""
Data loader with startup caching.

All CSV files are loaded once into memory on first access and reused
for every subsequent call.  Call ``preload_csvs()`` at application
startup to warm the cache so the first real request is instant.
"""

import logging
import time
import pandas as pd
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/raw")

# ── Module-level cache ──────────────────────────────────────────────
_patients_df = None
_admissions_df = None
_prescriptions_df = None
_pharmacy_df = None
_diagnoses_df = None


def load_patients():
    global _patients_df
    if _patients_df is None:
        t0 = time.perf_counter()
        _patients_df = pd.read_csv(DATA_DIR / "patients.csv")
        logger.info(f"⏱ CSV load patients.csv → {time.perf_counter()-t0:.3f}s ({len(_patients_df)} rows)")
    return _patients_df


def load_admissions():
    global _admissions_df
    if _admissions_df is None:
        t0 = time.perf_counter()
        _admissions_df = pd.read_csv(DATA_DIR / "admissions.csv")
        logger.info(f"⏱ CSV load admissions.csv → {time.perf_counter()-t0:.3f}s ({len(_admissions_df)} rows)")
    return _admissions_df


def load_prescriptions():
    global _prescriptions_df
    if _prescriptions_df is None:
        t0 = time.perf_counter()
        _prescriptions_df = pd.read_csv(DATA_DIR / "prescriptions.csv")
        logger.info(f"⏱ CSV load prescriptions.csv → {time.perf_counter()-t0:.3f}s ({len(_prescriptions_df)} rows)")
    return _prescriptions_df


def load_pharmacy():
    global _pharmacy_df
    if _pharmacy_df is None:
        t0 = time.perf_counter()
        _pharmacy_df = pd.read_csv(DATA_DIR / "pharmacy.csv")
        logger.info(f"⏱ CSV load pharmacy.csv → {time.perf_counter()-t0:.3f}s ({len(_pharmacy_df)} rows)")
    return _pharmacy_df


def load_diagnoses():
    global _diagnoses_df
    if _diagnoses_df is None:
        t0 = time.perf_counter()
        _diagnoses_df = pd.read_csv(DATA_DIR / "diagnoses_icd.csv")
        logger.info(f"⏱ CSV load diagnoses_icd.csv → {time.perf_counter()-t0:.3f}s ({len(_diagnoses_df)} rows)")
    return _diagnoses_df


def preload_csvs():
    """
    Warm the CSV caches at application startup.

    Call this from the FastAPI ``startup`` event so that
    the first real request is not penalised by disk I/O.
    """
    t0 = time.perf_counter()
    load_patients()
    load_admissions()
    load_prescriptions()
    load_pharmacy()
    load_diagnoses()
    logger.info(f"⏱ All CSV files preloaded in {time.perf_counter()-t0:.3f}s")
