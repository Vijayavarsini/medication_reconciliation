"""
Notification Service - Manages pharmacist-to-doctor DDI escalations
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from pydantic import ValidationError
from backend.app.db.database import ddi_notifications_collection
from backend.app.schemas.ddi import DDINotification, DDINotificationResponse
import logging

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for managing DDI escalation notifications"""

    @staticmethod
    def _to_utc_datetime(value):
        """Normalize datetime-like values to timezone-aware UTC datetimes."""
        if value is None:
            return None

        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)

        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    return parsed.replace(tzinfo=timezone.utc)
                return parsed.astimezone(timezone.utc)
            except ValueError:
                return datetime.now(timezone.utc)

        return datetime.now(timezone.utc)

    @staticmethod
    def _normalize_notification_doc(notif_doc: dict) -> dict:
        """Normalize legacy notification docs so response validation does not fail."""
        normalized = dict(notif_doc)

        if not normalized.get("notification_id"):
            normalized["notification_id"] = str(normalized.get("_id", "unknown"))

        if not normalized.get("escalated_by"):
            normalized["escalated_by"] = "unknown"

        normalized["created_at"] = NotificationService._to_utc_datetime(normalized.get("created_at"))

        if not normalized.get("escalated_at"):
            normalized["escalated_at"] = normalized.get("created_at") or datetime.now(timezone.utc)

        normalized["escalated_at"] = NotificationService._to_utc_datetime(normalized.get("escalated_at"))
        normalized["viewed_at"] = NotificationService._to_utc_datetime(normalized.get("viewed_at"))
        normalized["reviewed_at"] = NotificationService._to_utc_datetime(normalized.get("reviewed_at"))
        normalized["overridden_at"] = NotificationService._to_utc_datetime(normalized.get("overridden_at"))

        if not normalized.get("action_status"):
            normalized["action_status"] = "pending"

        return normalized

    @staticmethod
    def _to_notification_response(notif_doc: dict) -> Optional[DDINotificationResponse]:
        """Convert raw notification doc to response model, skipping malformed legacy rows."""
        try:
            normalized = NotificationService._normalize_notification_doc(notif_doc)
            return DDINotificationResponse(**normalized)
        except ValidationError as e:
            notification_id = notif_doc.get("notification_id") or notif_doc.get("_id")
            logger.warning(
                "Skipping malformed notification record %s due to validation error: %s",
                notification_id,
                e,
            )
            return None

    @staticmethod
    def _doctor_identity_candidates(doctor_id: Optional[str]) -> List[str]:
        """Build compatible doctor identity aliases for legacy/new records."""
        if not doctor_id:
            return []

        raw = str(doctor_id).strip()
        if not raw:
            return []

        candidates: list[str] = [raw]
        normalized = raw.lower()
        if normalized not in candidates:
            candidates.append(normalized)

        if normalized.startswith("doctor-"):
            suffix = normalized.split("-", 1)[1]
            if suffix.isdigit():
                compact = f"doctor{int(suffix)}"
                if compact not in candidates:
                    candidates.append(compact)

        if normalized.startswith("doctor") and normalized[6:].isdigit():
            legacy = f"doctor-{int(normalized[6:]):03d}"
            if legacy not in candidates:
                candidates.append(legacy)

        return candidates

    @staticmethod
    async def escalate_ddi_to_doctor(
        alert_id: str,
        subject_id: int,
        hadm_id: int,
        drug_a: str,
        drug_b: str,
        severity: str,
        source: str,
        evidence: Optional[str],
        pharmacist_id: str,
        doctor_id: str,
        escalation_reason: str
    ) -> DDINotification:
        """
        Create a notification to escalate DDI to doctor
        
        Args:
            alert_id: Associated DDI alert ID
            subject_id: Patient ID
            hadm_id: Admission ID
            drug_a: First drug
            drug_b: Second drug
            severity: Severity level
            source: Source of interaction data
            evidence: Details about interaction
            pharmacist_id: Pharmacist escalating
            doctor_id: Target doctor to escalate to
            escalation_reason: Why pharmacist is escalating
            
        Returns:
            Created DDINotification
        """
        try:
            now = datetime.now(timezone.utc)

            doctor_candidates = NotificationService._doctor_identity_candidates(doctor_id)
            pending_query = {
                "alert_id": alert_id,
                "action_status": "pending",
            }
            if doctor_candidates:
                pending_query["escalated_to"] = {"$in": doctor_candidates}
            else:
                pending_query["escalated_to"] = doctor_id

            existing_pending = await ddi_notifications_collection.find_one(
                pending_query,
                sort=[("escalated_at", -1)],
            )

            if existing_pending:
                update_fields = {
                    "severity": severity,
                    "source": source,
                    "evidence": evidence,
                    "escalated_by": pharmacist_id,
                    "escalated_at": now,
                    "escalation_reason": escalation_reason,
                }
                await ddi_notifications_collection.update_one(
                    {"notification_id": existing_pending["notification_id"]},
                    {"$set": update_fields},
                )
                existing_pending.update(update_fields)

                logger.info(
                    f"Notification updated: {existing_pending['notification_id']} for {drug_a} + {drug_b}"
                )
                return DDINotification(**existing_pending)

            notification_id = str(uuid.uuid4())

            notification_doc = {
                "notification_id": notification_id,
                "alert_id": alert_id,
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "drug_a": drug_a.lower(),
                "drug_b": drug_b.lower(),
                "severity": severity,
                "source": source,
                "evidence": evidence,
                "escalated_by": pharmacist_id,
                "escalated_to": doctor_id,
                "escalated_at": now,
                "escalation_reason": escalation_reason,
                "viewed_by_doctor": False,
                "viewed_at": None,
                "action_status": "pending",
                "created_at": now
            }

            result = await ddi_notifications_collection.insert_one(notification_doc)
            logger.info(f"Notification created: {notification_id} for {drug_a} + {drug_b}")

            return DDINotification(**notification_doc)

        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            raise

    @staticmethod
    async def get_notifications_for_doctor(
        doctor_id: str,
        action_status: Optional[str] = None
    ) -> List[DDINotificationResponse]:
        """
        Get all notifications for a specific doctor
        
        Args:
            doctor_id: Doctor user ID (will be added to notification when viewed)
            action_status: Optional filter by action status
            
        Returns:
            List of notifications
        """
        try:
            doctor_candidates = NotificationService._doctor_identity_candidates(doctor_id)
            query = {
                "action_status": action_status or "pending"
            }
            if doctor_candidates:
                query["escalated_to"] = {"$in": doctor_candidates}

            notifications = []
            async for notif_doc in ddi_notifications_collection.find(query).sort([
                ("escalated_at", -1)
            ]):
                parsed_notification = NotificationService._to_notification_response(notif_doc)
                if parsed_notification:
                    notifications.append(parsed_notification)

            return notifications

        except Exception as e:
            logger.error(f"Error fetching doctor notifications: {e}")
            raise

    @staticmethod
    async def get_pending_notifications() -> List[DDINotificationResponse]:
        """Get pending notifications, optionally filtered for a specific doctor."""
        return await NotificationService.get_pending_notifications_for_doctor()

    @staticmethod
    async def get_pending_notifications_for_doctor(
        doctor_id: Optional[str] = None
    ) -> List[DDINotificationResponse]:
        """Get all pending notifications, optionally filtered to one doctor."""
        try:
            query = {"action_status": "pending"}
            if doctor_id:
                doctor_candidates = NotificationService._doctor_identity_candidates(doctor_id)
                query["escalated_to"] = {"$in": doctor_candidates}

            notifications = []
            async for notif_doc in ddi_notifications_collection.find(query).sort([("escalated_at", -1)]):
                parsed_notification = NotificationService._to_notification_response(notif_doc)
                if parsed_notification:
                    notifications.append(parsed_notification)

            return notifications

        except Exception as e:
            logger.error(f"Error fetching pending notifications: {e}")
            raise

    @staticmethod
    async def mark_notification_viewed(notification_id: str, doctor_id: str) -> bool:
        """
        Mark notification as viewed by doctor
        
        Args:
            notification_id: Notification to mark
            doctor_id: Doctor viewing
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_notifications_collection.update_one(
                {"notification_id": notification_id},
                {
                    "$set": {
                        "viewed_by_doctor": True,
                        "viewed_at": datetime.now(timezone.utc),
                        "viewed_by": doctor_id
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Notification {notification_id} marked as viewed")
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking notification as viewed: {e}")
            raise

    @staticmethod
    async def mark_notification_reviewed(
        notification_id: str,
        doctor_id: str,
        doctor_note: Optional[str] = None,
        action_taken: str = "medication_adjusted"
    ) -> bool:
        """
        Mark notification as reviewed (doctor made decision)
        
        Args:
            notification_id: Notification to mark
            doctor_id: Doctor reviewing
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_notifications_collection.update_one(
                {"notification_id": notification_id},
                {
                    "$set": {
                        "action_status": "accepted",
                        "reviewed_at": datetime.now(timezone.utc),
                        "reviewed_by": doctor_id,
                        "doctor_note": doctor_note,
                        "action_taken": action_taken
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Notification {notification_id} marked as accepted")
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking notification as reviewed: {e}")
            raise

    @staticmethod
    async def mark_notification_overridden(notification_id: str, doctor_id: str) -> bool:
        """
        Mark notification as overridden (doctor overrode the alert)
        
        Args:
            notification_id: Notification to mark
            doctor_id: Doctor who overrode
            
        Returns:
            True if successful
        """
        try:
            result = await ddi_notifications_collection.update_one(
                {"notification_id": notification_id},
                {
                    "$set": {
                        "action_status": "overridden",
                        "overridden_at": datetime.now(timezone.utc),
                        "overridden_by": doctor_id
                    }
                }
            )

            if result.matched_count > 0:
                logger.info(f"Notification {notification_id} marked as overridden")
                return True

            return False

        except Exception as e:
            logger.error(f"Error marking notification as overridden: {e}")
            raise

    @staticmethod
    async def get_notification_by_id(notification_id: str) -> Optional[DDINotificationResponse]:
        """Get a specific notification by ID"""
        try:
            notif_doc = await ddi_notifications_collection.find_one({
                "notification_id": notification_id
            })
            return NotificationService._to_notification_response(notif_doc) if notif_doc else None
        except Exception as e:
            logger.error(f"Error fetching notification {notification_id}: {e}")
            raise

    @staticmethod
    async def get_notifications_for_admission(
        subject_id: int,
        hadm_id: int
    ) -> List[DDINotificationResponse]:
        """Get all notifications for a specific admission"""
        try:
            notifications = []
            async for notif_doc in ddi_notifications_collection.find({
                "subject_id": subject_id,
                "hadm_id": hadm_id
            }).sort([("escalated_at", -1)]):
                parsed_notification = NotificationService._to_notification_response(notif_doc)
                if parsed_notification:
                    notifications.append(parsed_notification)

            return notifications

        except Exception as e:
            logger.error(f"Error fetching notifications for admission: {e}")
            raise

    @staticmethod
    async def get_escalated_alerts_for_admission(
        subject_id: int,
        hadm_id: int,
        doctor_id: Optional[str] = None
    ) -> List[DDINotificationResponse]:
        """Get all escalated (notified) DDIs for an admission"""
        try:
            query = {
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "action_status": {"$in": ["pending", "accepted"]}
            }
            if doctor_id:
                doctor_candidates = NotificationService._doctor_identity_candidates(doctor_id)
                query["escalated_to"] = {"$in": doctor_candidates}

            notifications = []
            async for notif_doc in ddi_notifications_collection.find(query).sort([("escalated_at", -1)]):
                parsed_notification = NotificationService._to_notification_response(notif_doc)
                if parsed_notification:
                    notifications.append(parsed_notification)

            return notifications

        except Exception as e:
            logger.error(f"Error fetching escalated alerts: {e}")
            return []

    @staticmethod
    async def get_accepted_ddi_drugs_for_admission(
        subject_id: int, hadm_id: int
    ) -> List[dict]:
        """Get all drugs involved in accepted DDI alerts for an admission"""
        try:
            query = {
                "subject_id": subject_id,
                "hadm_id": hadm_id,
                "action_status": "accepted"
            }

            drugs_list = []
            async for notif_doc in ddi_notifications_collection.find(query):
                # Extract both drugs and severity from DDI alert
                drug_a = notif_doc.get("drug_a", "")
                drug_b = notif_doc.get("drug_b", "")
                severity = notif_doc.get("severity", "Unknown")

                if drug_a:
                    drugs_list.append({
                        "drug_name": drug_a,
                        "interacting_drug": drug_b,
                        "severity": severity
                    })

                if drug_b:
                    drugs_list.append({
                        "drug_name": drug_b,
                        "interacting_drug": drug_a,
                        "severity": severity
                    })

            return drugs_list

        except Exception as e:
            logger.error(f"Error fetching accepted DDI drugs: {e}")
            return []


# Singleton instance
notification_service = NotificationService()
