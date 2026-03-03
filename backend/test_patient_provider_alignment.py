from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth.dependencies import get_current_user
from backend.app.services.patient_provider_alignment_service import run_patient_provider_alignment


class FakeCursor:
    def __init__(self, docs):
        self.docs = docs

    async def to_list(self, length=1000):
        return self.docs[:length]


class FakeCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)
        return {"inserted_id": "fake-id"}

    async def find_one(self, query, sort=None):
        matches = []
        for doc in self.documents:
            if (
                doc.get("type") == query.get("type")
                and doc.get("subject_id") == query.get("subject_id")
                and doc.get("hadm_id") == query.get("hadm_id")
                and doc.get("dedupe_key") == query.get("dedupe_key")
            ):
                matches.append(doc)

        if not matches:
            return None

        return matches[-1]

    def find(self, query, projection):
        return FakeCursor([])


def test_run_patient_provider_alignment_detects_strict_mismatches():
    result = run_patient_provider_alignment(
        subject_id=10009628,
        hadm_id=25926192,
        provider_medications=[
            {"drug_name": "Warfarin", "dosage": "5 mg", "frequency": "daily"},
            {"drug_name": "Heparin", "dosage": "1000 units", "frequency": "bid"},
        ],
        patient_reported_medications=[
            {"drug_name": "Warfarin", "dosage": "2.5 mg", "frequency": "daily"},
            {"drug_name": "Metformin", "dosage": "500 mg", "frequency": "daily"},
        ],
    )

    assert result["mismatch_summary"]["missing_intake"] == 1
    assert result["mismatch_summary"]["extra_medication"] == 1
    assert result["mismatch_summary"]["incorrect_dose"] == 1
    assert result["adherence_risk"] == "high"
    assert result["discrepancy_signals"]["changes"]["missing"] == ["Heparin"]


def test_patient_provider_alignment_endpoint_success(monkeypatch):
    from backend.app.routers import patient_provider_alignment as alignment_router

    fake_alignment_collection = FakeCollection()
    fake_interaction_alerts = FakeCollection()

    monkeypatch.setattr(alignment_router, "patient_provider_alignment_collection", fake_alignment_collection)
    monkeypatch.setattr(alignment_router, "interaction_alerts_collection", fake_interaction_alerts)
    monkeypatch.setattr(alignment_router, "medication_admission_collection", FakeCollection())
    monkeypatch.setattr(alignment_router, "medication_pharmacy_collection", FakeCollection())
    monkeypatch.setattr(alignment_router, "medication_patient_reported_collection", FakeCollection())

    def mock_user():
        return {"username": "test_doctor", "role": "doctor", "sid": "test-session", "jti": "test-jti"}

    app.dependency_overrides[get_current_user] = mock_user
    try:
        client = TestClient(app)
        payload = {
            "subject_id": 10009628,
            "hadm_id": 25926192,
            "use_stored_sources": False,
            "provider_medications": [
                {"drug_name": "Warfarin", "dosage": "5 mg", "frequency": "daily"},
                {"drug_name": "Heparin", "dosage": "1000 units", "frequency": "bid"},
            ],
            "patient_reported_medications": [
                {"drug_name": "Warfarin", "dosage": "2.5 mg", "frequency": "daily"}
            ],
        }

        response = client.post("/alignment/patient-provider", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert body["success"] is True
        assert body["data"]["mismatch_summary"]["missing_intake"] == 1
        assert body["data"]["mismatch_summary"]["incorrect_dose"] == 1
        assert body["data"]["risk_prioritization"]["alert_level"] in {"medium", "high"}
        assert len(fake_alignment_collection.documents) == 1
        assert len(fake_interaction_alerts.documents) == 1
    finally:
        app.dependency_overrides.pop(get_current_user, None)
