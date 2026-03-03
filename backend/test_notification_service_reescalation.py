from datetime import datetime, timedelta, timezone

import pytest

from backend.app.services.notification_service import NotificationService
from backend.app.services import notification_service as notification_module


class FakeNotificationsCollection:
    def __init__(self, existing_doc):
        self.existing_doc = existing_doc
        self.update_calls = []
        self.insert_calls = []

    async def find_one(self, query, sort=None):
        return dict(self.existing_doc)

    async def update_one(self, query, update):
        self.update_calls.append({"query": query, "update": update})

        class Result:
            matched_count = 1

        return Result()

    async def insert_one(self, doc):
        self.insert_calls.append(doc)

        class Result:
            inserted_id = "fake-id"

        return Result()


@pytest.mark.asyncio
async def test_escalate_ddi_to_doctor_updates_existing_pending_notification(monkeypatch):
    old_time = datetime.now(timezone.utc) - timedelta(days=1)
    existing = {
        "notification_id": "n-existing",
        "alert_id": "a1",
        "subject_id": 1,
        "hadm_id": 2,
        "drug_a": "warfarin",
        "drug_b": "aspirin",
        "severity": "MEDIUM",
        "source": "OpenFDA",
        "evidence": "old evidence",
        "escalated_by": "pharm_old",
        "escalated_to": "doctor-001",
        "escalated_at": old_time,
        "escalation_reason": "old reason",
        "viewed_by_doctor": False,
        "viewed_at": None,
        "action_status": "pending",
        "created_at": old_time,
    }

    fake_collection = FakeNotificationsCollection(existing)
    monkeypatch.setattr(notification_module, "ddi_notifications_collection", fake_collection)

    result = await NotificationService.escalate_ddi_to_doctor(
        alert_id="a1",
        subject_id=1,
        hadm_id=2,
        drug_a="warfarin",
        drug_b="aspirin",
        severity="HIGH",
        source="OpenFDA",
        evidence="new evidence",
        pharmacist_id="pharm_new",
        doctor_id="doctor001",
        escalation_reason="new reason",
    )

    assert result.notification_id == "n-existing"

    assert len(fake_collection.update_calls) == 1
    assert len(fake_collection.insert_calls) == 0

    update_payload = fake_collection.update_calls[0]["update"]["$set"]
    assert update_payload["severity"] == "HIGH"
    assert update_payload["evidence"] == "new evidence"
    assert update_payload["escalation_reason"] == "new reason"
    assert update_payload["escalated_by"] == "pharm_new"
    assert update_payload["escalated_at"] > old_time
