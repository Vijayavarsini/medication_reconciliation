from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from backend.app.routers import ddi_alerts as ddi_alerts_router
from backend.app.routers.ddi_alerts import escalate_ddi_to_doctor
from backend.app.schemas.ddi import EscalateRequest


@pytest.mark.asyncio
async def test_escalate_endpoint_returns_current_escalated_at(monkeypatch):
    escalated_at = datetime.now(timezone.utc)

    async def fake_get_alert_by_id(alert_id: str):
        return SimpleNamespace(
            alert_id=alert_id,
            subject_id=10014354,
            hadm_id=22508257,
            drug_a="warfarin",
            drug_b="aspirin",
            severity="HIGH",
            source="OpenFDA",
            evidence="interaction evidence",
        )

    async def fake_escalate_ddi_to_doctor(**kwargs):
        return SimpleNamespace(notification_id="notif-001", escalated_at=escalated_at)

    async def fake_mark_alert_escalated(alert_id: str, notification_id: str):
        return True

    async def fake_log_event(**kwargs):
        return None

    monkeypatch.setattr(ddi_alerts_router.ddi_alert_service, "get_alert_by_id", fake_get_alert_by_id)
    monkeypatch.setattr(ddi_alerts_router.notification_service, "escalate_ddi_to_doctor", fake_escalate_ddi_to_doctor)
    monkeypatch.setattr(ddi_alerts_router.ddi_alert_service, "mark_alert_escalated", fake_mark_alert_escalated)
    monkeypatch.setattr(ddi_alerts_router.audit_service, "log_event", fake_log_event)

    payload = EscalateRequest(
        doctor_id="doctor-001",
        escalation_reason="High-risk interaction requires review",
    )
    response = await escalate_ddi_to_doctor(
        alert_id="alert-001",
        payload=payload,
        user={"role": "pharmacist", "username": "pharmacist-001"},
    )

    assert response["notification_id"] == "notif-001"
    assert response["status"] == "escalated"
    assert response["escalated_at"] == escalated_at
    assert response["escalated_at"].date() == datetime.now(timezone.utc).date()
