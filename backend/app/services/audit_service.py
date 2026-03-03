from datetime import datetime
from typing import List
from backend.app.schemas.audit import AuditEvent
from backend.app.db.database import audit_collection


class AuditService:

    def __init__(self):
        self.events: List[AuditEvent] = []

    async def log_event(
        self,
        subject_id: int,
        hadm_id: int,
        event_type: str,
        event_data: dict,
        drug_a: str = None,
        drug_b: str = None,
        risk: str = None,
        clinician_id: str = None,
        action_taken: str = None,
    ):
        event_data["timestamp"] = datetime.utcnow()

        # Create event dictionary
        event_dict = {
            "subject_id": subject_id,
            "hadm_id": hadm_id,
            "event_type": event_type,
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": risk,
            "clinician_id": clinician_id,
            "action_taken": action_taken,
            "timestamp": datetime.utcnow(),
        }

        # Save to MongoDB
        await audit_collection.insert_one(event_data)

        # Optional: keep in memory
        event = AuditEvent(**event_dict)
        self.events.append(event)

    def get_events(self):
        return self.events

    def get_recent_events(self, limit: int):
        if limit <= 0:
            return []
        return list(reversed(self.events))[:limit]


audit_service = AuditService()