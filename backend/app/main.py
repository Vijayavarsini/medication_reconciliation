import logging
import time

from fastapi import FastAPI
from backend.app.routers import patients
from backend.app.routers import reconciliation
from backend.app.routers import audit
from backend.app.db.database import client
from backend.app.db.migrations import (
    initialize_ddi_collections,
    initialize_reconciliation_indexes,
    initialize_admin_indexes,
)
from backend.app.auth.auth_router import router as auth_router
from backend.app.routers import alerts
from backend.app.routers.ddi_alerts import router as ddi_alerts_router
from backend.app.routers.dashboard import router as dashboard_router
from backend.app.routers.admin import router as admin_router
from backend.app.routers.timeline import router as timeline_router
from backend.app.routers.medication_integration import router as medication_integration_router
from backend.app.routers.normalization import router as normalization_router
from backend.app.routers.nlp import router as nlp_router
from backend.app.routers.patient_provider_alignment import router as patient_provider_alignment_router
from backend.app.auth.user_service import ensure_patient_auth_indexes
from backend.app.services.admissions_service import load_admissions_cache
from backend.app.utils.data_loader import preload_csvs
from backend.app.utils.profiling import ProfilingMiddleware
from backend.app.services.readmission_risk_service import preload_readmission_model
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import CORS_ORIGINS

logger = logging.getLogger(__name__)

# ── Configure profiling logger so timing shows up in console ────────
logging.getLogger("profiling").setLevel(logging.INFO)

app = FastAPI(title="Medication Reconciliation API", version="1.0.0")

# ── Middleware (CORS first, then Profiling) ──────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ProfilingMiddleware)

app.include_router(patients.router)
app.include_router(reconciliation.router)
app.include_router(audit.router)
app.include_router(dashboard_router)
app.include_router(auth_router)
app.include_router(alerts.router)
app.include_router(ddi_alerts_router)
app.include_router(timeline_router)
app.include_router(admin_router)
app.include_router(medication_integration_router)
app.include_router(normalization_router)
app.include_router(nlp_router)
app.include_router(patient_provider_alignment_router)

@app.get("/")
def health_check():
    return {"status": "ok"}


@app.on_event("startup")
async def startup_db():
    t_total = time.perf_counter()

    # 1️⃣  Pre-load all CSV files once into memory
    try:
        preload_csvs()
        logger.info("✓ CSV data preloaded into memory")
    except Exception as e:
        logger.error(f"Failed to preload CSVs: {e}")

    # 2️⃣  Load admissions cache for patient authentication
    try:
        load_admissions_cache()
        logger.info("✓ Admissions cache loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load admissions cache: {e}")

    # 3️⃣  Initialize DDI workflow v2 collections and indexes
    try:
        await initialize_ddi_collections()
        logger.info("✓ DDI workflow v2 collections initialized")
    except Exception as e:
        logger.error(f"Failed to initialize DDI collections: {e}")

    # 4️⃣  Create performance indexes on reconciliations collection
    try:
        await initialize_reconciliation_indexes()
        logger.info("✓ Reconciliation performance indexes created")
    except Exception as e:
        logger.error(f"Failed to create reconciliation indexes: {e}")

    # 5️⃣  Create admin user indexes
    try:
        await initialize_admin_indexes()
        logger.info("✓ Admin user indexes created")
    except Exception as e:
        logger.error(f"Failed to create admin user indexes: {e}")

    # 6️⃣  Ensure patient auth indexes
    try:
        await ensure_patient_auth_indexes()
        logger.info("✓ Patient auth indexes verified")
    except Exception as e:
        logger.error(f"Failed to ensure patient auth indexes: {e}")

    # 7️⃣  Preload readmission risk model
    try:
        preload_readmission_model()
    except Exception as e:
        logger.error(f"Failed to preload readmission model: {e}")

    elapsed = time.perf_counter() - t_total
    logger.info(f"✓ MongoDB connected and indexes ensured — startup took {elapsed:.3f}s")