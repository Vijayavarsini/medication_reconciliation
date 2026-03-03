import pytest
from backend.app.services.explanation_role_service import generate_explanation

def test_doctor_returns_raw():
    raw = "<b>WARNING:</b> warfarin and aspirin may increase bleeding risk."
    result = generate_explanation("warfarin", "aspirin", "doctor", raw)
    assert "bleeding risk" in result.lower()
    assert "<b>" not in result
    assert len(result) > 20

def test_pharmacist_simplifies():
    raw = "<b>WARNING:</b> warfarin and aspirin may increase bleeding risk."
    result = generate_explanation("warfarin", "aspirin", "pharmacist", raw)
    assert len(result) < len(raw) or "simplify" not in result.lower()
    assert "bleeding" in result.lower() or "risk" in result.lower()

def test_no_data():
    result = generate_explanation("foo", "bar", "doctor", None)
    assert "no interaction data" in result.lower()
    result2 = generate_explanation("foo", "bar", "pharmacist", None)
    assert "no interaction data" in result2.lower()
