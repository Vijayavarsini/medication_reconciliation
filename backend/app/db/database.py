from motor.motor_asyncio import AsyncIOMotorClient
from backend.app.config import MONGO_URL, MONGO_DB_NAME

client = AsyncIOMotorClient(MONGO_URL)

db = client[MONGO_DB_NAME]

# Collections
users_collection = db["users"]
sessions_collection = db["sessions"]
reconciliation_collection = db["reconciliations"]
audit_collection = db["audit_logs"]
override_collection = db["alert_overrides"]
medication_admission_collection = db["medication_admission"]
medication_pharmacy_collection = db["medication_pharmacy"]
medication_patient_reported_collection = db["medication_patient_reported"]
interaction_alerts_collection = db["interaction_alerts"]
patient_provider_alignment_collection = db["patient_provider_alignment"]

# DDI Workflow v2 Collections
ddi_alerts_collection = db["ddi_alerts"]
ddi_notifications_collection = db["ddi_notifications"]
ddi_overrides_v2_collection = db["ddi_overrides_v2"]