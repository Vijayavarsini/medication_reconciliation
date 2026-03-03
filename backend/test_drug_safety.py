from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth.dependencies import get_current_user
from backend.app.services.drug_safety_service import run_drug_safety_detection


class FakeInsertResult:
    inserted_id = "interaction-alert-id"


class FakeInteractionAlertsCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)
        return FakeInsertResult()


def test_run_drug_safety_detection_prioritizes_high_and_filters_fatigue(monkeypatch):
    from backend.app.services import drug_safety_service

    monkeypatch.setattr(drug_safety_service, "_lookup_conditions", lambda subject_id, hadm_id: {"renal_impairment"})
    monkeypatch.setattr(drug_safety_service, "_lookup_patient_age", lambda subject_id: 72)
    monkeypatch.setattr(drug_safety_service, "_check_openfda_availability", lambda drug_name: None)

    medications = [
        {"name": "Warfarin", "dose": "7 mg"},
        {"name": "Heparin", "dose": "10 mg"},
        {"name": "Ibuprofen", "dose": "1600 mg"},
    ]

    result = run_drug_safety_detection(subject_id=10009628, hadm_id=25926192, medications=medications)

    assert result["severity"] == "high"
    assert len(result["interaction_details"]) > 0

    severities = [alert["severity"] for alert in result["interaction_details"] if alert["alert_type"] != "system_warning"]
    assert all(sev in {"high", "medium"} for sev in severities)
    assert severities[0] == "high"


def test_run_drug_safety_detection_returns_partial_with_openfda_warning(monkeypatch):
    from backend.app.services import drug_safety_service

    monkeypatch.setattr(drug_safety_service, "_lookup_conditions", lambda subject_id, hadm_id: set())
    monkeypatch.setattr(drug_safety_service, "_lookup_patient_age", lambda subject_id: 40)

    def warning(drug_name):
        return {
            "alert_type": "system_warning",
            "severity": "low",
            "title": f"OpenFDA lookup unavailable for {drug_name}",
            "drugs": [drug_name],
            "condition": None,
            "evidence": "OpenFDA request failed",
            "source": "OpenFDA",
        }

    monkeypatch.setattr(drug_safety_service, "_check_openfda_availability", warning)

    result = run_drug_safety_detection(
        subject_id=10009628,
        hadm_id=25926192,
        medications=[{"name": "Acetaminophen", "dose": "500 mg"}],
    )

    assert result["severity"] == "low"
    assert len(result["interaction_details"]) == 1
    assert result["interaction_details"][0]["alert_type"] == "system_warning"


def test_drug_safety_endpoint_persists_alerts(monkeypatch):
    from backend.app.routers import reconciliation as reconciliation_router
    from backend.app.services import drug_safety_service

    fake_collection = FakeInteractionAlertsCollection()
    monkeypatch.setattr(reconciliation_router, "interaction_alerts_collection", fake_collection)
    monkeypatch.setattr(drug_safety_service, "_lookup_conditions", lambda subject_id, hadm_id: {"renal_impairment"})
    monkeypatch.setattr(drug_safety_service, "_lookup_patient_age", lambda subject_id: 70)
    monkeypatch.setattr(drug_safety_service, "_check_openfda_availability", lambda drug_name: None)

    def mock_user():
        return {"username": "test_doctor", "role": "doctor", "sid": "test-session", "jti": "test-jti"}

    app.dependency_overrides[get_current_user] = mock_user
    try:
        client = TestClient(app)
        payload = {
            "subject_id": 10009628,
            "hadm_id": 25926192,
            "medications": [
                {"name": "Warfarin", "dose": "7 mg"},
                {"name": "Heparin", "dose": "10 mg"},
            ],
        }

        response = client.post("/reconciliation/drug-safety", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert set(body.keys()) == {"severity", "interaction_details", "recommended_action"}
        assert body["severity"] in {"high", "medium", "low"}

        assert len(fake_collection.documents) == 1
        assert fake_collection.documents[0]["type"] == "drug_safety_interaction_detection"
        assert fake_collection.documents[0]["subject_id"] == 10009628
        assert fake_collection.documents[0]["hadm_id"] == 25926192
    finally:
        app.dependency_overrides.pop(get_current_user, None)
