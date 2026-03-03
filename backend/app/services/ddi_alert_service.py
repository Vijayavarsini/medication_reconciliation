"""
DDI Alert Service - Manages persistent DDI alert records
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from backend.app.db.database import ddi_alerts_collection, ddi_notifications_collection
from backend.app.schemas.ddi import DDIAlert, DDIStatus, DDIAlertResponse
import logging

logger = logging.getLogger(__name__)


class DDIAlertService:
    """Service for managing DDI alerts in the workflow"""

    @staticmethod
    async def create_ddi_alert(
        subject_id: int,
        hadm_id: int,
        drug_a: str,
        drug_b: str,
        severity: str,
        source: str,
        evidence: Optional[str] = None
    ) -> DDIAlert:
        """
        Create a new DDI alert record
        Status: DETECTED (initial state)
        
        Args:
            subject_id: Patient ID
            hadm_id: Admission ID
            drug_a: First drug name
            drug_b: Second drug name
            severity: HIGH, MEDIUM, or LOW
            source: Source of detection (e.g., "OpenFDA")
            evidence: Optional details about the interaction
            
        Returns:
            Created DDIAlert object
        """
        try:
            alert_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc)
            expires_at = now + timedelta(days=30)  # Alert expires after 30 days

            alert_doc = {
                "alert_id": alert_id,
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "drug_a": drug_a.lower(),
                "drug_b": drug_b.lower(),
                "severity": severity,
                "source": source,
                "evidence": evidence,
                "status": DDIStatus.DETECTED,
                "detected_at": now,
                "expires_at": expires_at,
                "created_at": now
            }

            result = await ddi_alerts_collection.insert_one(alert_doc)
            logger.info(f"DDI alert created: {alert_id} for {drug_a} + {drug_b}")

            return DDIAlert(**alert_doc)

        except Exception as e:
            logger.error(f"Error creating DDI alert: {e}")
            raise

    @staticmethod
    async def get_alerts_for_admission(
        subject_id: int,
        hadm_id: int,
        status: Optional[DDIStatus] = None
    ) -> List[DDIAlertResponse]:
        """
        Get all DDI alerts for a specific admission
        
        Args:
            subject_id: Patient ID
            hadm_id: Admission ID
            status: Optional filter by status
            
        Returns:
            List of DDI alerts
        """
        try:
            query = {
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "status": {"$ne": DDIStatus.LEGACY}  # Exclude legacy
            }

            if status:
                query["status"] = status

            alerts = []
            async for alert_doc in ddi_alerts_collection.find(query).sort([("detected_at", -1)]):
                # Get escalation info
                escalation_count = await ddi_notifications_collection.count_documents({
                    "alert_id": alert_doc["alert_id"]
                })
                last_escalation = await ddi_notifications_collection.find_one(
                    {"alert_id": alert_doc["alert_id"]},
                    sort=[("escalated_at", -1)]
                )

                alert_doc["escalation_count"] = escalation_count
                alert_doc["last_escalated_at"] = last_escalation.get("escalated_at") if last_escalation else None
                alert_doc["is_escalated"] = escalation_count > 0

                alerts.append(DDIAlertResponse(**alert_doc))

            return alerts

        except Exception as e:
            logger.error(f"Error fetching alerts for admission {hadm_id}: {e}")
            raise

    @staticmethod
    async def get_alerts_by_status(
        status: DDIStatus,
        limit: int = 1000
    ) -> List[DDIAlertResponse]:
        """
        Get all alerts with a specific status
        
        Args:
            status: Alert status to filter by
            limit: Maximum number of results
            
        Returns:
            List of matching alerts
        """
        try:
            alerts = []
            async for alert_doc in ddi_alerts_collection.find({
                "status": status
            }).limit(limit).sort([("detected_at", -1)]):
                alerts.append(DDIAlertResponse(**alert_doc))

            return alerts

        except Exception as e:
            logger.error(f"Error fetching alerts by status {status}: {e}")
            raise

    @staticmethod
    async def get_alerts_by_status_paginated(
        status: DDIStatus,
        *,
        skip: int = 0,
        limit: int = 25,
        subject_id: Optional[int] = None,
        hadm_id: Optional[int] = None,
        severity: Optional[str] = None,
        source: Optional[str] = None,
        drug_query: Optional[str] = None,
    ) -> Tuple[List[DDIAlertResponse], int]:
        """
        Get alerts for a status with pagination and optional filtering.

        Returns:
            Tuple of (alerts, total_count_before_pagination)
        """
        try:
            query: Dict[str, object] = {"status": status}

            if subject_id is not None:
                query["subject_id"] = subject_id
            if hadm_id is not None:
                query["hadm_id"] = hadm_id
            if severity:
                query["severity"] = {"$regex": f"^{severity.strip()}$", "$options": "i"}
            if source:
                query["source"] = {"$regex": f"^{source.strip()}$", "$options": "i"}
            if drug_query:
                escaped = drug_query.strip()
                if escaped:
                    query["$or"] = [
                        {"drug_a": {"$regex": escaped, "$options": "i"}},
                        {"drug_b": {"$regex": escaped, "$options": "i"}},
                    ]

            total_count = await ddi_alerts_collection.count_documents(query)

            alerts: List[DDIAlertResponse] = []
            cursor = ddi_alerts_collection.find(query).sort([("detected_at", -1)]).skip(skip).limit(limit)
            async for alert_doc in cursor:
                alerts.append(DDIAlertResponse(**alert_doc))

            return alerts, total_count

        except Exception as e:
            logger.error(f"Error fetching paginated alerts by status {status}: {e}")
            raise

    @staticmethod
    async def get_alert_by_id(alert_id: str) -> Optional[DDIAlert]:
        """Get a specific alert by ID"""
        try:
            alert_doc = await ddi_alerts_collection.find_one({"alert_id": alert_id})
            return DDIAlert(**alert_doc) if alert_doc else None
        except Exception as e:
            logger.error(f"Error fetching alert {alert_id}: {e}")
            raise

    @staticmethod
    async def mark_alert_escalated(alert_id: str, notification_id: str) -> bool:
        """
        Mark an alert as escalated (update status to ESCALATED)
        
        Args:
            alert_id: Alert to update
            notification_id: Associated notification ID
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_alerts_collection.update_one(
                {"alert_id": alert_id},
                {
                    "$set": {
                        "status": DDIStatus.ESCALATED,
                        "escalated_at": datetime.now(timezone.utc),
                        "last_notification_id": notification_id
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Alert {alert_id} marked as escalated")
                return True
            else:
                logger.warning(f"Alert {alert_id} not found")
                return False

        except Exception as e:
            logger.error(f"Error marking alert as escalated: {e}")
            raise

    @staticmethod
    async def mark_alert_reviewed(alert_id: str, doctor_id: str) -> bool:
        """
        Mark an alert as reviewed by doctor (update status to REVIEWED)
        
        Args:
            alert_id: Alert to update
            doctor_id: Doctor who reviewed
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_alerts_collection.update_one(
                {"alert_id": alert_id},
                {
                    "$set": {
                        "status": DDIStatus.REVIEWED,
                        "reviewed_at": datetime.now(timezone.utc),
                        "reviewed_by": doctor_id
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Alert {alert_id} marked as reviewed")
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking alert as reviewed: {e}")
            raise

    @staticmethod
    async def mark_alert_overridden(alert_id: str, doctor_id: str, override_id: str) -> bool:
        """
        Mark an alert as overridden
        
        Args:
            alert_id: Alert to update
            doctor_id: Doctor who overrode
            override_id: Associated override record ID
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_alerts_collection.update_one(
                {"alert_id": alert_id},
                {
                    "$set": {
                        "status": DDIStatus.OVERRIDDEN,
                        "overridden_at": datetime.now(timezone.utc),
                        "overridden_by": doctor_id,
                        "override_id": override_id
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Alert {alert_id} marked as overridden")
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking alert as overridden: {e}")
            raise

    @staticmethod
    async def get_detected_alerts_count(subject_id: int, hadm_id: int) -> int:
        """Get count of detected (non-escalated) DDIs for an admission"""
        try:
            count = await ddi_alerts_collection.count_documents({
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "status": DDIStatus.DETECTED
            })
            return count
        except Exception as e:
            logger.error(f"Error counting detected alerts: {e}")
            return 0

    @staticmethod
    async def get_escalated_alerts_count(subject_id: int, hadm_id: int) -> int:
        """Get count of escalated DDIs for an admission"""
        try:
            count = await ddi_alerts_collection.count_documents({
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "status": {"$in": [DDIStatus.ESCALATED, DDIStatus.REVIEWED, DDIStatus.OVERRIDDEN]}
            })
            return count
        except Exception as e:
            logger.error(f"Error counting escalated alerts: {e}")
            return 0


# Singleton instance
ddi_alert_service = DDIAlertService()
