import logging

from backend.app.db.database import users_collection
from backend.app.auth.security import hash_password, verify_password
from backend.app.schemas.auth import ALLOWED_ROLES
from backend.app.services.admissions_service import is_valid_admission
from datetime import datetime
from pymongo import ReturnDocument

logger = logging.getLogger(__name__)


def _default_approval_status(role: str) -> str:
    # All users are auto-approved on registration
    return "approved"

async def create_user(
    username: str,
    password: str,
    role: str,
    subject_id: int | None = None,
    hadm_id: int | None = None,
):
    """Create user account. Patients no longer use this flow (authenticated via admissions.csv)."""
    normalized_role = (role or "patient").strip().lower()
    if normalized_role not in ALLOWED_ROLES:
        return {"error": "Invalid role"}
    
    # Patient signup is disabled - patients authenticate via admissions.csv
    if normalized_role == "patient":
        return {"error": "Patient accounts cannot be created via signup. Patients authenticate using subject_id and hadm_id from admissions.csv."}

    existing = await users_collection.find_one({"username": username})
    if existing:
        return {"error": "User already exists"}

    # Only allow clinician roles to create accounts
    if normalized_role not in ["doctor", "pharmacist", "admin"]:
        return {"error": f"Unsupported role: {normalized_role}. Only clinician roles (doctor, pharmacist, admin) can be created."}

    hashed = hash_password(password)
    approval_status = _default_approval_status(normalized_role)

    user = {
        "username": username,
        "password": hashed,
        "role": normalized_role,
        "approval_status": approval_status,
        "approved_by": None,
        "approved_at": None,
        "status": "active",
        "disabled_at": None,
        "disabled_by": None,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    await users_collection.insert_one(user)

    return {
        "message": "User created successfully",
        "username": username,
        "role": normalized_role,
        "approval_status": approval_status
    }

async def authenticate_user(username: str, password: str):
    user = await users_collection.find_one({"username": username})

    if not user:
        return None

    if user.get("status", "active") == "disabled":
        return None

    if not verify_password(password, user["password"]):
        return None

    return user


async def authenticate_patient(subject_id: int, hadm_id: int):
    """
    Authenticate patient against admissions.csv source of truth.
    
    No user record creation needed - admissions.csv is the authoritative
    source of patient credentials. Returns synthetic user dict if valid.
    
    Args:
        subject_id: Patient unique identifier
        hadm_id: Hospital admission identifier
    
    Returns:
        User dict with role, subject_id, hadm_id if valid admission record exists
        None if not found in admissions.csv
    """
    try:
        if is_valid_admission(subject_id, hadm_id):
            # Return synthetic user dict (no DB lookup needed)
            return {
                "username": f"patient_{subject_id}_{hadm_id}",  # synthetic username for logging
                "role": "patient",
                "subject_id": int(subject_id),
                "hadm_id": int(hadm_id),
                "approval_status": "approved",  # patients always approved from CSV
                "created_at": datetime.utcnow(),
                "_source": "admissions_csv"  # marker that this came from CSV, not DB
            }
        return None
    except Exception as e:
        logger.error(f"Patient authentication error: {e}")
        raise


async def get_user_by_username(username: str):
    return await users_collection.find_one({"username": username})


async def list_available_doctors():
    cursor = users_collection.find(
        {
            "role": "doctor",
            "approval_status": "approved"
        },
        {
            "_id": 0,
            "username": 1
        }
    ).sort("username", 1)

    doctors = []
    async for user in cursor:
        username = user.get("username")
        if username:
            doctors.append(
                {
                    "doctor_id": username,
                    "username": username
                }
            )

    return doctors


async def list_pending_clinicians():
    cursor = users_collection.find(
        {
            "role": {"$in": ["doctor", "pharmacist"]},
            "approval_status": "pending"
        },
        {
            "_id": 0,
            "username": 1,
            "role": 1,
            "created_at": 1
        }
    ).sort("created_at", 1)

    pending = []
    async for user in cursor:
        pending.append(user)
    return pending


async def approve_clinician(username: str, approved_by: str):
    result = await users_collection.find_one_and_update(
        {
            "username": username,
            "role": {"$in": ["doctor", "pharmacist"]}
        },
        {
            "$set": {
                "approval_status": "approved",
                "approved_by": approved_by,
                "approved_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }
        },
        return_document=ReturnDocument.AFTER
    )

    return result


async def ensure_patient_auth_indexes():
    """
    Deprecated: Patient authentication no longer uses users collection.
    Patients authenticate via admissions.csv instead. This function is kept
    for backward compatibility but does not create any indexes.
    """
    pass