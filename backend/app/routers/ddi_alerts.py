"""
DDI Alerts Router - Endpoints for pharmacist DDI management and doctor escalations
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from datetime import datetime

from backend.app.auth.dependencies import require_role, get_current_user
from backend.app.services.ddi_alert_service import ddi_alert_service
from backend.app.services.notification_service import notification_service
from backend.app.services.audit_service import audit_service
from backend.app.services.explanation_rewrite_service import format_ddi_explanation_for_role
from backend.app.schemas.ddi import (
    EscalateRequest,
    EscalateDDIResponse,
    AcceptDDIRequest,
    DDIAlertResponse,
    DDINotificationResponse,
    PharmacistDDIResponse,
    DoctorDDIResponse,
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/ddi-alerts",
    tags=["DDI Alerts"]
)


async def _format_evidence_for_role(items, role: str):
    formatted_items = []
    evidence_cache = {}

    for item in items:
        if hasattr(item, "model_dump"):
            payload = item.model_dump()
        elif isinstance(item, dict):
            payload = dict(item)
        else:
            payload = item.__dict__.copy()

        raw_evidence = payload.get("evidence")
        if raw_evidence in evidence_cache:
            formatted = evidence_cache[raw_evidence]
        else:
            formatted = await format_ddi_explanation_for_role(raw_evidence, role)
            evidence_cache[raw_evidence] = formatted

        payload["evidence"] = formatted
        payload["evidence_summary"] = formatted
        payload["evidence_full"] = raw_evidence or formatted

        formatted_items.append(payload)

    return formatted_items


@router.get(
    "/{subject_id}/{hadm_id}",
    response_model=list[DDIAlertResponse]
)
async def get_pharmacist_ddi_alerts(
    subject_id: int,
    hadm_id: int,
    user=Depends(require_role(["pharmacist", "admin"]))
):
    """
    Get all detected DDI alerts for an admission
    PHARMACIST ONLY: All detected DDIs with escalation status
    """
    try:
        alerts = await ddi_alert_service.get_alerts_for_admission(subject_id, hadm_id)
        return await _format_evidence_for_role(alerts, "pharmacist")
    except Exception as e:
        logger.error(f"Error fetching DDI alerts: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch DDI alerts")


@router.get(
    "/escalated/{subject_id}/{hadm_id}",
    response_model=list[DDINotificationResponse]
)
async def get_doctor_escalated_ddis(
    subject_id: int,
    hadm_id: int,
    user=Depends(require_role(["doctor", "admin"]))
):
    """
    Get only escalated DDI alerts for an admission
    DOCTOR ONLY: Only DDIs that pharmacist escalated to display
    """
    try:
        doctor_id = None
        if isinstance(user, dict):
            if user.get("role") == "doctor":
                doctor_id = user.get("username") or user.get("user_id")
        else:
            if getattr(user, "role", None) == "doctor":
                doctor_id = getattr(user, "username", None) or getattr(user, "user_id", None)

        notifications = await notification_service.get_escalated_alerts_for_admission(
            subject_id, hadm_id, doctor_id=doctor_id
        )
        return await _format_evidence_for_role(notifications, "doctor")
    except Exception as e:
        logger.error(f"Error fetching escalated DDIs: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch escalated DDIs")


@router.post("/{alert_id}/escalate", response_model=EscalateDDIResponse)
async def escalate_ddi_to_doctor(
    alert_id: str,
    payload: EscalateRequest,
    user=Depends(require_role(["pharmacist", "admin"]))
):
    """
    Pharmacist escalates a DDI to doctor for review
    
    Args:
        alert_id: DDI alert ID to escalate
        payload: Escalation reason
        
    Returns:
        Notification details
    """
    try:
        # Get current alert details
        alert = await ddi_alert_service.get_alert_by_id(alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="DDI alert not found")
        
        if isinstance(user, dict):
            pharmacist_id = user.get("username") or user.get("user_id")
        else:
            pharmacist_id = getattr(user, "username", None) or getattr(user, "user_id", None)

        if not pharmacist_id:
            raise HTTPException(status_code=400, detail="Unable to resolve pharmacist identity")
        
        # Create notification
        notification = await notification_service.escalate_ddi_to_doctor(
            alert_id=alert_id,
            subject_id=alert.subject_id,
            hadm_id=alert.hadm_id,
            drug_a=alert.drug_a,
            drug_b=alert.drug_b,
            severity=alert.severity,
            source=alert.source,
            evidence=alert.evidence,
            pharmacist_id=pharmacist_id,
            doctor_id=payload.doctor_id,
            escalation_reason=payload.escalation_reason
        )
        
        # Mark alert as escalated
        await ddi_alert_service.mark_alert_escalated(alert_id, notification.notification_id)
        
        # Audit log
        await audit_service.log_event(
            subject_id=alert.subject_id,
            hadm_id=alert.hadm_id,
            event_type="DDI_ESCALATED",
            event_data={
                "alert_id": alert_id,
                "notification_id": notification.notification_id,
                "drug_a": alert.drug_a,
                "drug_b": alert.drug_b,
                "escalated_by": pharmacist_id,
                "reason": payload.escalation_reason
            }
        )
        
        logger.info(f"DDI {alert_id} escalated by {pharmacist_id}")
        
        return {
            "notification_id": notification.notification_id,
            "status": "escalated",
            "message": "DDI alert escalated to doctor for review",
            "escalated_at": notification.escalated_at,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error escalating DDI: {e}")
        raise HTTPException(status_code=500, detail="Failed to escalate DDI")


@router.post("/notifications/{notification_id}/accept")
async def accept_escalated_ddi(
    notification_id: str,
    payload: AcceptDDIRequest,
    user=Depends(require_role(["doctor", "admin"]))
):
    """
    Doctor accepts escalated DDI after medication adjustment.
    """
    try:
        notification = await notification_service.get_notification_by_id(notification_id)
        if not notification:
            raise HTTPException(status_code=404, detail="DDI notification not found")

        if isinstance(user, dict):
            doctor_id = user.get("username") or user.get("user_id")
        else:
            doctor_id = getattr(user, "username", None) or getattr(user, "user_id", None)

        if not doctor_id:
            raise HTTPException(status_code=400, detail="Unable to resolve doctor identity")

        doctor_note = payload.doctor_note.strip() if payload.doctor_note else None

        notification_updated = await notification_service.mark_notification_reviewed(
            notification_id=notification_id,
            doctor_id=doctor_id,
            doctor_note=doctor_note,
            action_taken="medication_adjusted"
        )
        if not notification_updated:
            raise HTTPException(status_code=404, detail="DDI notification not found")

        alert_updated = await ddi_alert_service.mark_alert_reviewed(
            alert_id=notification.alert_id,
            doctor_id=doctor_id
        )
        if not alert_updated:
            raise HTTPException(status_code=404, detail="DDI alert not found")

        await audit_service.log_event(
            subject_id=notification.subject_id,
            hadm_id=notification.hadm_id,
            event_type="DDI_ACCEPTED",
            event_data={
                "notification_id": notification_id,
                "alert_id": notification.alert_id,
                "drug_a": notification.drug_a,
                "drug_b": notification.drug_b,
                "accepted_by": doctor_id,
                "doctor_note": doctor_note,
                "action_taken": "medication_adjusted"
            }
        )

        return {
            "notification_id": notification_id,
            "alert_id": notification.alert_id,
            "status": "accepted",
            "action_taken": "medication_adjusted",
            "message": "DDI accepted"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error accepting DDI notification {notification_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to accept escalated DDI")


@router.get("/pending-review")
async def get_pending_ddi_alerts(
    page: int = Query(default=1, ge=1, description="1-based page number"),
    page_size: int = Query(default=25, ge=1, le=100, description="Items per page"),
    subject_id: int | None = Query(default=None, description="Optional patient filter"),
    hadm_id: int | None = Query(default=None, description="Optional admission filter"),
    severity: str | None = Query(default=None, description="Optional severity filter (high|medium|low)"),
    source: str | None = Query(default=None, description="Optional source filter"),
    drug_query: str | None = Query(default=None, description="Optional substring match on drug_a/drug_b"),
    user=Depends(require_role(["pharmacist", "admin"]))
):
    """
    Pharmacist dashboard: Get all detected DDIs pending review
    (Not yet escalated)
    """
    try:
        from backend.app.schemas.ddi import DDIStatus

        skip = (page - 1) * page_size
        alerts, total_count = await ddi_alert_service.get_alerts_by_status_paginated(
            DDIStatus.DETECTED,
            skip=skip,
            limit=page_size,
            subject_id=subject_id,
            hadm_id=hadm_id,
            severity=severity,
            source=source,
            drug_query=drug_query,
        )
        
        return {
            "pending_count": total_count,
            "alerts": alerts,
            "page": page,
            "page_size": page_size,
            "returned_count": len(alerts),
            "has_next": (skip + len(alerts)) < total_count,
        }
    except Exception as e:
        logger.error(f"Error fetching pending alerts: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch pending alerts")


@router.get("/my-escalations")
async def get_doctor_escalations(
    user=Depends(require_role(["doctor", "admin"]))
):
    """
    Doctor dashboard: Get all escalations sent to this doctor
    Returns pending escalations assigned to the current doctor.
    """
    try:
        if isinstance(user, dict):
            doctor_id = user.get("username") or user.get("user_id")
        else:
            doctor_id = getattr(user, "username", None) or getattr(user, "user_id", None)

        if not doctor_id:
            raise HTTPException(status_code=400, detail="Unable to resolve doctor identity")
        
        notifications = await notification_service.get_pending_notifications_for_doctor(doctor_id=doctor_id)
        
        return {
            "escalation_count": len(notifications),
            "doctor_id": doctor_id,
            "notifications": notifications
        }
    except Exception as e:
        logger.error(f"Error fetching doctor escalations: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch escalations")


@router.patch("/{alert_id}/status")
async def update_alert_status(
    alert_id: str,
    new_status: str,
    user=Depends(require_role(["admin"]))
):
    """
    Admin only: Manually update alert status
    
    Allowed statuses: detected, escalated, reviewed, overridden, legacy
    """
    try:
        from backend.app.schemas.ddi import DDIStatus
        
        # Validate status
        try:
            status = DDIStatus(new_status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {new_status}")
        
        # Get alert
        alert = await ddi_alert_service.get_alert_by_id(alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        
        admin_id = user.get("user_id") if isinstance(user, dict) else getattr(user, "user_id", "unknown")
        
        # Update status (simplified - in production would use versioned update)
        from backend.app.db.database import ddi_alerts_collection
        await ddi_alerts_collection.update_one(
            {"alert_id": alert_id},
            {
                "$set": {
                    "status": status,
                    "updated_at": datetime.utcnow(),
                    "updated_by": admin_id
                }
            }
        )
        
        # Audit
        await audit_service.log_event(
            subject_id=alert.subject_id,
            hadm_id=alert.hadm_id,
            event_type="ALERT_STATUS_UPDATED",
            event_data={
                "alert_id": alert_id,
                "old_status": alert.status,
                "new_status": status,
                "updated_by": admin_id
            }
        )
        
        return {
            "alert_id": alert_id,
            "new_status": status,
            "message": "Alert status updated"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating alert status: {e}")
        raise HTTPException(status_code=500, detail="Failed to update alert")
