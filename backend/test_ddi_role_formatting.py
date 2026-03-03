import pytest

from backend.app.routers import ddi_alerts as ddi_router
from backend.app.services import explanation_rewrite_service as rewrite_service


def test_sanitize_text_for_external_llm_redacts_identifiers():
    text = "Call 555-123-4567 or email dr.smith@hospital.org on 2026-03-03 with id 123456789."
    sanitized = rewrite_service.sanitize_text_for_external_llm(text)
    assert "[REDACTED_PHONE]" in sanitized
    assert "[REDACTED_EMAIL]" in sanitized
    assert "[REDACTED_DATE]" in sanitized
    assert "[REDACTED_ID]" in sanitized


@pytest.mark.asyncio
async def test_format_ddi_explanation_for_role_skips_short_text(monkeypatch):
    monkeypatch.setattr(rewrite_service, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(rewrite_service, "DDI_GROQ_MIN_WORDS", 100)

    async def fake_call(_messages):
        raise AssertionError("Groq should not be called for short explanations")

    monkeypatch.setattr(rewrite_service, "_call_groq_chat", fake_call)
    result = await rewrite_service.format_ddi_explanation_for_role(
        "Short evidence text.",
        "doctor",
    )

    assert result == "Short evidence text."


@pytest.mark.asyncio
async def test_format_ddi_explanation_for_role_uses_groq(monkeypatch):
    monkeypatch.setattr(rewrite_service, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(rewrite_service, "DDI_GROQ_MIN_WORDS", 3)

    async def fake_call(_messages):
        return "Rewritten clinical summary."

    monkeypatch.setattr(rewrite_service, "_call_groq_chat", fake_call)
    result = await rewrite_service.format_ddi_explanation_for_role(
        "This interaction may increase bleeding risk and requires monitoring.",
        "doctor",
    )

    assert result == "Rewritten clinical summary."


@pytest.mark.asyncio
async def test_format_ddi_explanation_for_role_falls_back_on_error(monkeypatch):
    monkeypatch.setattr(rewrite_service, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(rewrite_service, "DDI_GROQ_MIN_WORDS", 3)

    async def fake_call(_messages):
        raise RuntimeError("timeout")

    monkeypatch.setattr(rewrite_service, "_call_groq_chat", fake_call)
    raw = "Evidence with mechanism, severity, and management guidance."
    result = await rewrite_service.format_ddi_explanation_for_role(raw, "pharmacist")

    assert result == raw


@pytest.mark.asyncio
async def test_format_ddi_explanation_for_role_pharmacist_attempts_with_meaningful_short_text(monkeypatch):
    monkeypatch.setattr(rewrite_service, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(rewrite_service, "DDI_GROQ_MIN_WORDS", 100)

    called = {"value": False}

    async def fake_call(_messages):
        called["value"] = True
        return "Simplified pharmacist summary."

    monkeypatch.setattr(rewrite_service, "_call_groq_chat", fake_call)
    result = await rewrite_service.format_ddi_explanation_for_role(
        "Monitor INR closely for bleeding risk.",
        "pharmacist",
    )

    assert called["value"] is True
    assert result == "Simplified pharmacist summary."



@pytest.mark.asyncio
async def test_format_ddi_explanation_for_role_uses_cached_value_when_groq_fails(monkeypatch):
    monkeypatch.setattr(rewrite_service, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(rewrite_service, "DDI_GROQ_MIN_WORDS", 3)

    calls = {"n": 0}

    async def fake_call(_messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return "Cached formatted evidence."
        raise RuntimeError("rate limit")

    monkeypatch.setattr(rewrite_service, "_call_groq_chat", fake_call)
    raw = "This interaction may increase bleeding risk and requires careful monitoring."

    first = await rewrite_service.format_ddi_explanation_for_role(raw, "pharmacist")
    second = await rewrite_service.format_ddi_explanation_for_role(raw, "pharmacist")

    assert first == "Cached formatted evidence."
    assert second == "Cached formatted evidence."


@pytest.mark.asyncio
async def test_pharmacist_endpoint_formats_evidence(monkeypatch):
    async def fake_get_alerts_for_admission(_subject_id, _hadm_id):
        return [
            {
                "alert_id": "a1",
                "subject_id": 1,
                "hadm_id": 2,
                "drug_a": "warfarin",
                "drug_b": "aspirin",
                "severity": "HIGH",
                "source": "OpenFDA",
                "evidence": "Raw pharmacist evidence",
                "status": "detected",
                "detected_at": "2026-03-03T00:00:00",
                "escalation_count": 0,
                "last_escalated_at": None,
                "is_escalated": False,
            }
        ]

    async def fake_format(text, role):
        return f"{role.upper()}::{text}"

    monkeypatch.setattr(ddi_router.ddi_alert_service, "get_alerts_for_admission", fake_get_alerts_for_admission)
    monkeypatch.setattr(ddi_router, "format_ddi_explanation_for_role", fake_format)

    result = await ddi_router.get_pharmacist_ddi_alerts(1, 2, user={"role": "pharmacist", "username": "pharm1"})
    assert result[0]["evidence"] == "PHARMACIST::Raw pharmacist evidence"


@pytest.mark.asyncio
async def test_doctor_endpoint_formats_evidence(monkeypatch):
    async def fake_get_escalated(_subject_id, _hadm_id, doctor_id=None):
        assert doctor_id == "doc1"
        return [
            {
                "notification_id": "n1",
                "alert_id": "a1",
                "subject_id": 1,
                "hadm_id": 2,
                "drug_a": "warfarin",
                "drug_b": "aspirin",
                "severity": "HIGH",
                "source": "OpenFDA",
                "evidence": "Raw doctor evidence",
                "escalated_by": "pharm1",
                "escalated_to": "doc1",
                "escalated_at": "2026-03-03T00:00:00",
                "escalation_reason": None,
                "action_status": "pending",
            }
        ]

    async def fake_format(text, role):
        return f"{role.upper()}::{text}"

    monkeypatch.setattr(ddi_router.notification_service, "get_escalated_alerts_for_admission", fake_get_escalated)
    monkeypatch.setattr(ddi_router, "format_ddi_explanation_for_role", fake_format)

    result = await ddi_router.get_doctor_escalated_ddis(1, 2, user={"role": "doctor", "username": "doc1"})
    assert result[0]["evidence"] == "DOCTOR::Raw doctor evidence"
    assert result[0]["evidence_summary"] == "DOCTOR::Raw doctor evidence"
    assert result[0]["evidence_full"] == "Raw doctor evidence"
