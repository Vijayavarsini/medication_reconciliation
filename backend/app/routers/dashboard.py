import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends
from backend.app.db.database import reconciliation_collection, audit_collection, users_collection, sessions_collection, ddi_notifications_collection
from backend.app.auth.dependencies import require_role
from backend.app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dashboard", tags=["Clinical Dashboard"])


@router.get("/pharmacist-kpis")
async def pharmacist_kpis(
    user=Depends(require_role(["pharmacist", "doctor", "admin"]))
):
    t0 = time.perf_counter()

    metrics_pipeline = [
        {
            "$match": {
                "risk.level": "High",
                "risk.score": {"$exists": True},
            }
        },
        {
            "$addFields": {
                "canonical_hadm_id": {"$ifNull": ["$current_hadm_id", "$hadm_id"]}
            }
        },
        {
            "$sort": {"created_at": -1}
        },
        {
            "$group": {
                "_id": {
                    "subject_id": "$subject_id",
                    "hadm_id": "$canonical_hadm_id",
                },
                "doc": {"$first": "$$ROOT"},
            }
        },
        {
            "$replaceRoot": {"newRoot": "$doc"}
        },
        {
            "$project": {
                "_id": 0,
                "ddi_count": {"$size": {"$ifNull": ["$ddi_alerts", []]}},
            }
        },
        {
            "$group": {
                "_id": None,
                "total_alerts": {"$sum": "$ddi_count"},
                "patients_with_alerts": {
                    "$sum": {
                        "$cond": [{"$gt": ["$ddi_count", 0]}, 1, 0]
                    }
                },
            }
        },
    ]

    aggregated = await reconciliation_collection.aggregate(metrics_pipeline).to_list(length=1)
    metric_doc = aggregated[0] if aggregated else {"total_alerts": 0, "patients_with_alerts": 0}

    today_start_utc = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    overrides_today = await ddi_notifications_collection.count_documents(
        {
            "action_status": "overridden",
            "overridden_at": {"$gte": today_start_utc},
        }
    )

    elapsed = time.perf_counter() - t0
    logger.info(f"⏱ /dashboard/pharmacist-kpis: total={elapsed:.3f}s")

    return {
        "total_alerts": int(metric_doc.get("total_alerts", 0) or 0),
        "patients_with_alerts": int(metric_doc.get("patients_with_alerts", 0) or 0),
        "overrides_today": int(overrides_today or 0),
        "last_updated": datetime.utcnow().isoformat(),
    }


@router.get("/doctor-kpis")
async def doctor_kpis(
    user=Depends(require_role(["doctor", "admin"]))
):
    t0 = time.perf_counter()

    metrics_pipeline = [
        {
            "$match": {
                "risk.level": "High",
                "risk.score": {"$exists": True},
            }
        },
        {
            "$addFields": {
                "canonical_hadm_id": {"$ifNull": ["$current_hadm_id", "$hadm_id"]}
            }
        },
        {
            "$sort": {"created_at": -1}
        },
        {
            "$group": {
                "_id": {
                    "subject_id": "$subject_id",
                    "hadm_id": "$canonical_hadm_id",
                },
                "doc": {"$first": "$$ROOT"},
            }
        },
        {
            "$replaceRoot": {"newRoot": "$doc"}
        },
        {
            "$project": {
                "_id": 0,
                "subject_id": 1,
                "hadm_id": "$canonical_hadm_id",
                "ddi_count": {"$size": {"$ifNull": ["$ddi_alerts", []]}},
            }
        },
    ]

    patient_docs = await reconciliation_collection.aggregate(metrics_pipeline).to_list(length=None)

    high_risk_patients = len(patient_docs)
    total_ddi_alerts = sum(int(doc.get("ddi_count", 0) or 0) for doc in patient_docs)

    reviewed_count = 0
    for doc in patient_docs:
        subject_id = doc.get("subject_id")
        hadm_id = doc.get("hadm_id")
        if subject_id is None or hadm_id is None:
            continue

        reviewed = False
        try:
            notifications = await NotificationService.get_notifications_for_admission(
                subject_id=int(subject_id),
                hadm_id=int(hadm_id),
            )
            action_statuses = {
                str(notification.action_status).lower()
                for notification in notifications
                if getattr(notification, "action_status", None)
            }
            reviewed = (not notifications) or ("pending" not in action_statuses)
        except Exception:
            logger.exception(
                "Failed to compute reviewed KPI for subject_id=%s hadm_id=%s",
                subject_id,
                hadm_id,
            )

        if reviewed:
            reviewed_count += 1

    elapsed = time.perf_counter() - t0
    logger.info(f"⏱ /dashboard/doctor-kpis: total={elapsed:.3f}s")

    return {
        "high_risk_patients": int(high_risk_patients),
        "total_ddi_alerts": int(total_ddi_alerts),
        "patients_reviewed": int(reviewed_count),
        "last_updated": datetime.utcnow().isoformat(),
    }


@router.get("/high-risk")
async def high_risk_patients(
    user=Depends(require_role(["doctor", "pharmacist", "admin"]))
):
    t0 = time.perf_counter()

    pipeline = [
        {
            "$match": {
                "risk.level": "High",
                "risk.score": {"$exists": True},
            }
        },
        {
            "$addFields": {
                "canonical_hadm_id": {"$ifNull": ["$current_hadm_id", "$hadm_id"]}
            }
        },
        {
            "$sort": {"created_at": -1}
        },
        {
            "$group": {
                "_id": {
                    "subject_id": "$subject_id",
                    "hadm_id": "$canonical_hadm_id",
                },
                "doc": {"$first": "$$ROOT"},
            }
        },
        {
            "$replaceRoot": {"newRoot": "$doc"}
        },
        {
            "$sort": {"risk.score": -1}
        },
        {
            "$limit": 10
        },
        # 🔹 Project only the fields we need — reduces data transfer
        {
            "$project": {
                "_id": 0,
                "subject_id": 1,
                "current_hadm_id": 1,
                "hadm_id": 1,
                "risk.score": 1,
                "ddi_alerts": 1,
                "readmission_risk": 1,
                "reconciled_medications": 1,
                "changes": 1,
            }
        },
    ]

    t_query = time.perf_counter()
    results = reconciliation_collection.aggregate(pipeline)

    patients = []
    async for doc in results:
        hadm_id = doc.get("current_hadm_id") or doc.get("hadm_id")
        subject_id = doc.get("subject_id")
        reviewed = False
        try:
            notifications = await NotificationService.get_notifications_for_admission(
                subject_id=int(subject_id),
                hadm_id=int(hadm_id),
            )
            action_statuses = {
                str(notification.action_status).lower()
                for notification in notifications
                if getattr(notification, "action_status", None)
            }
            reviewed = not notifications or "pending" not in action_statuses
        except Exception:
            logger.exception(
                "Failed to compute review status for subject_id=%s hadm_id=%s",
                subject_id,
                hadm_id,
            )

        patients.append({
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "risk_score": (doc.get("risk") or {}).get("score", 0),
            "ddi_count": len(doc.get("ddi_alerts") or []),
            "readmission_risk": doc.get("readmission_risk"),
            "reconciled_medications": doc.get("reconciled_medications") or [],
            "changes": doc.get("changes") or {},
            "reviewed": reviewed,
        })

    t_end = time.perf_counter()
    logger.info(
        f"⏱ /dashboard/high-risk: query={t_end - t_query:.3f}s, "
        f"total={t_end - t0:.3f}s, results={len(patients)}"
    )

    return patients


@router.get("/patient-me")
async def patient_dashboard_summary(
    user=Depends(require_role(["patient"]))
):
    t0 = time.perf_counter()
    subject_id = user.get("subject_id")
    hadm_id = user.get("hadm_id")

    if subject_id is None or hadm_id is None:
        return {
            "subject_id": None,
            "hadm_id": None,
            "risk": {"level": "Low", "score": 0, "factors": []},
            "medications": [],
            "alerts": [],
            "show_cleaned_medications": False,
            "has_accepted_alerts": False,
            "has_overridden_alerts": False,
            "admissions": [],
            "last_updated": None,
        }

    # Read pre-computed reconciliation from DB (never trigger inline computation)
    # Check for both int and string subject_id for maximum compatibility
    query_sid = int(subject_id)
    query_hadm_id = int(hadm_id)
    latest = await reconciliation_collection.find_one(
        {
            "$or": [
                {"subject_id": query_sid},
                {"subject_id": str(query_sid)}
            ],
            "$and": [
                {
                    "$or": [
                        {"current_hadm_id": query_hadm_id},
                        {"current_hadm_id": str(query_hadm_id)},
                        {"hadm_id": query_hadm_id},
                        {"hadm_id": str(query_hadm_id)},
                    ]
                }
            ],
            "risk.score": {"$exists": True},
        },
        sort=[("created_at", -1)],
    )

    if latest is None:
        # No pre-computed data — return placeholder instead of running the full pipeline
        logger.info(
            f"⏱ /dashboard/patient-me: no cached data for subject_id={subject_id}, "
            f"returning placeholder ({time.perf_counter() - t0:.3f}s)"
        )
        return {
            "subject_id": int(subject_id),
            "hadm_id": query_hadm_id,
            "risk": {"level": "Low", "score": 0, "factors": ["Review Pending"]},
            "medications": [],
            "alerts": [
                {
                    "type": "info",
                    "message": "Clinical review is currently in progress. Your medication list and safety alerts will appear here as soon as they are verified by your healthcare team.",
                }
            ],
            "show_cleaned_medications": False,
            "has_accepted_alerts": False,
            "has_overridden_alerts": False,
            "admissions": [],
            "last_updated": None,
        }

    risk = latest.get("risk") or {"level": "Low", "score": 0, "factors": []}

    alerts = []
    for ddi in latest.get("ddi_alerts") or []:
        drug_a = ddi.get("drug_a")
        drug_b = ddi.get("drug_b")
        risk_level = ddi.get("risk", "unknown")
        if drug_a and drug_b:
            alerts.append(
                {
                    "type": "warning",
                    "message": f"{drug_a} and {drug_b}: {risk_level} interaction risk",
                }
            )

    for therapeutic_dup in latest.get("therapeutic_duplication_alerts") or []:
        reason = therapeutic_dup.get("reason")
        if reason:
            alerts.append({"type": "warning", "message": reason})

    prioritization = latest.get("risk_prioritization") or {}
    prioritization_message = prioritization.get("message")
    if prioritization_message:
        alerts.append({"type": "info", "message": prioritization_message})

    # Use cached admissions data (from admissions_service startup cache)
    from backend.app.services.admissions_service import _admissions_cache
    from backend.app.utils.data_loader import load_admissions

    admissions = []
    if _admissions_cache:
        matching_hadm_ids = sorted(
            [h_id for s_id, h_id in _admissions_cache if s_id == int(subject_id)],
            reverse=True,
        )
        if matching_hadm_ids:
            try:
                admissions_df = load_admissions()  # Returns cached DataFrame instantly
                patient_admissions = admissions_df[
                    admissions_df["subject_id"] == int(subject_id)
                ].copy()
                if not patient_admissions.empty:
                    patient_admissions = patient_admissions.sort_values(
                        "admittime", ascending=False
                    )
                    for _, row in patient_admissions.iterrows():
                        admissions.append(
                            {
                                "hadm_id": int(row["hadm_id"]),
                                "admittime": str(row.get("admittime") or ""),
                                "dischtime": str(row.get("dischtime") or ""),
                                "admission_type": str(
                                    row.get("admission_type") or ""
                                ),
                            }
                        )
            except Exception:
                pass

    latest_hadm_id = query_hadm_id

    has_accepted_alerts = False
    has_overridden_alerts = False
    show_cleaned_medications = False
    try:
        notifications = await NotificationService.get_notifications_for_admission(
            subject_id=int(subject_id),
            hadm_id=int(latest_hadm_id),
        )
        action_statuses = {
            str(notification.action_status).lower()
            for notification in notifications
            if getattr(notification, "action_status", None)
        }

        if not notifications:
            show_cleaned_medications = True
        elif action_statuses:
            show_cleaned_medications = all(
                status == "overridden" for status in action_statuses
            )

        has_accepted_alerts = "accepted" in action_statuses
        has_overridden_alerts = "overridden" in action_statuses
    except Exception:
        logger.exception(
            "Failed to compute patient DDI action status flags for subject_id=%s hadm_id=%s",
            subject_id,
            latest_hadm_id,
        )

    elapsed = time.perf_counter() - t0
    logger.info(f"⏱ /dashboard/patient-me: total={elapsed:.3f}s")

    return {
        "subject_id": int(subject_id),
        "hadm_id": int(latest_hadm_id),
        "risk": {
            "level": risk.get("level", "Low"),
            "score": risk.get("score", 0),
            "factors": risk.get("factors") or [],
        },
        "medications": latest.get("reconciled_medications") or [],
        "alerts": alerts,
        "show_cleaned_medications": show_cleaned_medications,
        "has_accepted_alerts": has_accepted_alerts,
        "has_overridden_alerts": has_overridden_alerts,
        "admissions": admissions,
        "last_updated": latest.get("updated_at") or latest.get("created_at"),
    }


@router.get("/admin-summary")
async def admin_summary(
    user=Depends(require_role(["admin"]))
):
    t0 = time.perf_counter()
    total_users = await users_collection.count_documents({})
    active_sessions = await sessions_collection.count_documents(
        {"revoked": {"$ne": True}}
    )
    reconciliations = await reconciliation_collection.count_documents({})

    logger.info(f"⏱ /dashboard/admin-summary: total={time.perf_counter() - t0:.3f}s")

    return {
        "total_users": total_users,
        "active_sessions": active_sessions,
        "reconciliations": reconciliations,
    }
