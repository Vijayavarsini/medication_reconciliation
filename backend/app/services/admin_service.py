import math
from datetime import datetime
from typing import Optional

from backend.app.db.database import (
    users_collection,
    ddi_alerts_collection,
    ddi_overrides_v2_collection,
)
from backend.app.schemas.admin import StatusLiteral
from backend.app.services.audit_service import audit_service
from backend.app.services.openfda_status_service import openfda_status_service
from backend.app.utils.data_loader import load_admissions
from backend.app.auth.security import hash_password
from pymongo import ReturnDocument


DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


async def get_admin_overview() -> dict:
    doctors = await users_collection.count_documents({"role": "doctor"})
    pharmacists = await users_collection.count_documents({"role": "pharmacist"})
    admins = await users_collection.count_documents({"role": "admin"})

    admissions = load_admissions()
    patients = int(admissions["subject_id"].nunique())

    total_users = doctors + pharmacists

    total_alerts = await ddi_alerts_collection.count_documents({})
    overridden_alerts = await ddi_overrides_v2_collection.count_documents({})
    high_severity_alerts = await ddi_alerts_collection.count_documents(
        {
            "$or": [
                {"severity": {"$regex": "^high$", "$options": "i"}},
                {"risk": {"$regex": "^high$", "$options": "i"}},
            ]
        }
    )

    recent_activity = audit_service.get_recent_events(5)

    return {
        "total_users": total_users,
        "doctors": doctors,
        "pharmacists": pharmacists,
        "admins": admins,
        "patients": patients,
        "total_alerts": total_alerts,
        "overridden_alerts": overridden_alerts,
        "high_severity_alerts": high_severity_alerts,
        "openfda_status": openfda_status_service.get_status(),
        "recent_activity": recent_activity,
    }


def _normalize_page_size(page_size: Optional[int]) -> int:
    if not page_size:
        return DEFAULT_PAGE_SIZE
    return max(1, min(int(page_size), MAX_PAGE_SIZE))


def _normalize_page(page: Optional[int]) -> int:
    if not page:
        return 1
    return max(1, int(page))


async def list_users(
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    search: Optional[str] = None,
    role: Optional[str] = None,
    status: Optional[str] = None,
) -> dict:
    page = _normalize_page(page)
    page_size = _normalize_page_size(page_size)

    query: dict = {"role": {"$in": ["admin", "doctor", "pharmacist"]}}

    if search:
        query["username"] = {"$regex": search, "$options": "i"}

    if role:
        query["role"] = role

    if status == "active":
        query["$or"] = [{"status": "active"}, {"status": {"$exists": False}}]
    elif status:
        query["status"] = status

    total = await users_collection.count_documents(query)
    total_pages = max(1, math.ceil(total / page_size))
    skip = (page - 1) * page_size

    items = []
    cursor = users_collection.find(
        query,
        {
            "_id": 0,
            "username": 1,
            "role": 1,
            "status": 1,
            "created_at": 1,
        },
    ).sort("created_at", -1).skip(skip).limit(page_size)

    async for user in cursor:
        items.append(
            {
                "username": user.get("username"),
                "role": user.get("role"),
                "status": user.get("status", "active"),
                "created_at": user.get("created_at"),
            }
        )

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }


async def create_user_admin(username: str, password: str, role: str, status: StatusLiteral) -> dict:
    existing = await users_collection.find_one({"username": username})
    if existing:
        return {"error": "User already exists"}

    hashed = hash_password(password)
    now = datetime.utcnow()

    user_doc = {
        "username": username,
        "password": hashed,
        "role": role,
        "approval_status": "approved",
        "approved_by": None,
        "approved_at": None,
        "status": status,
        "disabled_at": now if status == "disabled" else None,
        "disabled_by": None,
        "created_at": now,
        "updated_at": now,
    }

    await users_collection.insert_one(user_doc)

    return {
        "username": username,
        "role": role,
        "status": status,
        "created_at": now,
    }


async def update_user_admin(username: str, role: Optional[str] = None) -> dict | None:
    updates = {"updated_at": datetime.utcnow()}
    if role:
        updates["role"] = role

    result = await users_collection.find_one_and_update(
        {"username": username},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
        projection={"_id": 0, "username": 1, "role": 1, "status": 1, "created_at": 1},
    )

    return result


async def update_user_status(username: str, status: StatusLiteral, admin_username: str) -> dict | None:
    updates = {
        "status": status,
        "updated_at": datetime.utcnow(),
        "disabled_at": datetime.utcnow() if status == "disabled" else None,
        "disabled_by": admin_username if status == "disabled" else None,
    }

    result = await users_collection.find_one_and_update(
        {"username": username},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
        projection={"_id": 0, "username": 1, "role": 1, "status": 1, "created_at": 1},
    )

    return result
