from datetime import datetime, timezone

import pytest

from backend.app.services.notification_service import NotificationService
from backend.app.services import notification_service as notification_module


class FakeCursor:
    def __init__(self, docs):
        self._docs = docs

    def sort(self, _spec):
        return self

    def __aiter__(self):
        async def _gen():
            for doc in self._docs:
                yield doc

        return _gen()


class FakeNotificationsCollection:
    def __init__(self, docs):
        self._docs = docs

    def find(self, _query):
        return FakeCursor(self._docs)


@pytest.mark.asyncio
async def test_get_notifications_for_admission_handles_null_escalated_by(monkeypatch):
    legacy_doc = {
        "notification_id": "n-legacy",
        "alert_id": "a-legacy",
        "subject_id": 10003400,
        "hadm_id": 20214994,
        "drug_a": "warfarin",
        "drug_b": "aspirin",
        "severity": "HIGH",
        "source": "OpenFDA",
        "evidence": "legacy evidence",
        "escalated_by": None,
        "escalated_to": "doctor-001",
        "escalated_at": datetime.now(timezone.utc),
        "action_status": "pending",
    }

    monkeypatch.setattr(
        notification_module,
        "ddi_notifications_collection",
        FakeNotificationsCollection([legacy_doc]),
    )

    notifications = await NotificationService.get_notifications_for_admission(10003400, 20214994)

    assert len(notifications) == 1
    assert notifications[0].notification_id == "n-legacy"
    assert notifications[0].escalated_by == "unknown"


@pytest.mark.asyncio
async def test_get_notifications_for_admission_skips_malformed_records(monkeypatch):
    malformed_doc = {
        "notification_id": "n-bad",
        "subject_id": 10003400,
        "hadm_id": 20214994,
        "drug_a": "warfarin",
        "drug_b": "aspirin",
        "severity": "HIGH",
        "source": "OpenFDA",
        "evidence": "legacy evidence",
        "escalated_by": "pharmacist-001",
        "escalated_to": "doctor-001",
        "escalated_at": datetime.now(timezone.utc),
        "action_status": "pending",
    }
    valid_doc = {
        "notification_id": "n-good",
        "alert_id": "a-good",
        "subject_id": 10003400,
        "hadm_id": 20214994,
        "drug_a": "warfarin",
        "drug_b": "aspirin",
        "severity": "HIGH",
        "source": "OpenFDA",
        "evidence": "valid evidence",
        "escalated_by": "pharmacist-001",
        "escalated_to": "doctor-001",
        "escalated_at": datetime.now(timezone.utc),
        "action_status": "pending",
    }

    monkeypatch.setattr(
        notification_module,
        "ddi_notifications_collection",
        FakeNotificationsCollection([malformed_doc, valid_doc]),
    )

    notifications = await NotificationService.get_notifications_for_admission(10003400, 20214994)

    assert len(notifications) == 1
    assert notifications[0].notification_id == "n-good"


@pytest.mark.asyncio
async def test_get_notifications_for_admission_normalizes_naive_legacy_timestamp(monkeypatch):
    legacy_doc = {
        "notification_id": "n-naive",
        "alert_id": "a-naive",
        "subject_id": 10003400,
        "hadm_id": 20214994,
        "drug_a": "warfarin",
        "drug_b": "aspirin",
        "severity": "HIGH",
        "source": "OpenFDA",
        "evidence": "legacy evidence",
        "escalated_by": "pharmacist-001",
        "escalated_to": "doctor-001",
        "escalated_at": "2026-03-03T05:12:50",
        "action_status": "pending",
    }

    monkeypatch.setattr(
        notification_module,
        "ddi_notifications_collection",
        FakeNotificationsCollection([legacy_doc]),
    )

    notifications = await NotificationService.get_notifications_for_admission(10003400, 20214994)

    assert len(notifications) == 1
    assert notifications[0].escalated_at.tzinfo == timezone.utc
