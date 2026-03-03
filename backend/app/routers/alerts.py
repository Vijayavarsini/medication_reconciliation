from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
import uuid
import logging

from backend.app.schemas.override import (
    AlertOverrideRequest,
    AlertOverrideResponse
)
from backend.app.schemas.ddi import OverrideRequestV2
from backend.app.db.database import (
    override_collection,
    ddi_overrides_v2_collection
)
from backend.app.auth.dependencies import require_role

from backend.app.services.ddi_alert_service import ddi_alert_service
from backend.app.services.notification_service import notification_service
from backend.app.services.audit_service import audit_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["Alert Management"])


@router.post("/override", response_model=AlertOverrideResponse)
async def override_alert(
    request: AlertOverrideRequest,
    user=Depends(require_role(["doctor", "pharmacist"]))
):
    """
    Override alert - BACKWARD COMPATIBLE endpoint
    Supports both v1 and v2 workflows
    """
    data = request.dict()

    data["clinician"] = user["username"]
    data["event_type"] = "ALERT_OVERRIDE"
    data["timestamp"] = datetime.utcnow()

    # Insert into legacy collection for backward compatibility
    await override_collection.insert_one(data)

    return {
        "message": "Alert override recorded successfully",
        "timestamp": data["timestamp"]
    }


@router.post("/override/v2")
async def override_escalated_ddi(
    request: OverrideRequestV2,
    user=Depends(require_role(["doctor", "admin"]))
):
    """
    Override an escalated DDI alert (v2 workflow)
    
    Args:
        request: Override request with notification_id
        user: Current user (doctor)
        
    Returns:
        Override confirmation with ID
    """
    try:
        doctor_id = user.get("user_id") if isinstance(user, dict) else getattr(user, "user_id", "unknown")
        doctor_name = user.get("username") if isinstance(user, dict) else getattr(user, "username", "unknown")
        
        # Get notification to verify it exists
        notification = await notification_service.get_notification_by_id(request.notification_id)
        if not notification:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        # Get alert details
        alert = await ddi_alert_service.get_alert_by_id(notification.alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Associated alert not found")
        
        override_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        # Create override record in v2 collection
        override_doc = {
            "override_id": override_id,
            "notification_id": request.notification_id,
            "alert_id": notification.alert_id,
            "subject_id": notification.subject_id,
            "hadm_id": notification.hadm_id,
            "drug_a": notification.drug_a,
            "drug_b": notification.drug_b,
            "override_reason": request.override_reason,
            "action_taken": request.action_taken,
            "clinical_justification": request.clinical_justification,
            "doctor_id": doctor_id,
            "doctor_name": doctor_name,
            "override_at": now,
            "severity_before": notification.severity,
            "created_at": now
        }
        
        result = await ddi_overrides_v2_collection.insert_one(override_doc)
        logger.info(f"DDI override created: {override_id}")
        
        # Update alert status to OVERRIDDEN
        await ddi_alert_service.mark_alert_overridden(alert.alert_id, doctor_id, override_id)
        
        # Update notification status to OVERRIDDEN
        await notification_service.mark_notification_overridden(request.notification_id, doctor_id)
        
        # Audit log
        await audit_service.log_event(
            subject_id=notification.subject_id,
            hadm_id=notification.hadm_id,
            event_type="DDI_OVERRIDDEN",
            event_data={
                "override_id": override_id,
                "alert_id": alert.alert_id,
                "notification_id": request.notification_id,
                "drug_a": notification.drug_a,
                "drug_b": notification.drug_b,
                "doctor_id": doctor_id,
                "reason": request.override_reason,
                "action": request.action_taken
            }
        )
        
        return {
            "override_id": override_id,
            "status": "overridden",
            "message": "DDI alert overridden successfully",
            "timestamp": now,
            "notification_id": request.notification_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error overriding DDI: {e}")
        raise HTTPException(status_code=500, detail="Failed to override DDI alert")
