from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth.dependencies import get_current_user
from backend.app.services.clinical_note_analysis_service import analyze_clinical_note


class FakeInsertResult:
    inserted_id = "clinical-note-log-id"


class FakeReconciliationCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)
        return FakeInsertResult()


def _sample_reconciliation_output():
    return {
        "missing": [
            {"name": "Metformin", "dose": "500 mg", "frequency": "BID", "is_chronic": True}
        ],
        "added": [
            {"name": "Aspirin", "dose": "81 mg", "frequency": "daily", "is_chronic": False}
        ],
        "modified": [
            {
                "name": "Lisinopril",
                "pre_dose": "10 mg",
                "post_dose": "20 mg",
                "pre_frequency": "daily",
                "post_frequency": "daily",
            }
        ],
        "unchanged": [],
    }


def test_analyze_clinical_note_flags_intentional_and_unexplained():
    discharge_summary_text = (
        "Metformin discontinued due to renal decline. "
        "Lisinopril dose adjusted because blood pressure remained elevated."
    )
    report = analyze_clinical_note(discharge_summary_text, _sample_reconciliation_output())

    intentional_names = {entry["medication_name"] for entry in report["intentional_changes"]}
    unexplained_names = {entry["medication_name"] for entry in report["unexplained_changes"]}

    assert "Metformin" in intentional_names
    assert "Lisinopril" in intentional_names
    assert "Aspirin" in unexplained_names


def test_analyze_clinical_note_detects_temporary_stop_phrase():
    reconciliation_output = {
        "missing": [
            {"name": "Warfarin", "dose": "5 mg", "frequency": "daily", "is_chronic": True}
        ],
        "added": [],
        "modified": [],
        "unchanged": [],
    }
    discharge_summary_text = "Warfarin temporarily stopped before procedure."

    report = analyze_clinical_note(discharge_summary_text, reconciliation_output)
    assert len(report["intentional_changes"]) == 1
    assert report["intentional_changes"][0]["matched_phrase"] == "temporarily stopped"


def test_clinical_note_analysis_endpoint_returns_expected_shape_and_logs(monkeypatch):
    from backend.app.routers import reconciliation as reconciliation_router

    fake_collection = FakeReconciliationCollection()
    monkeypatch.setattr(reconciliation_router, "reconciliation_collection", fake_collection)

    def mock_user():
        return {"username": "test_doctor", "role": "doctor", "sid": "test-session", "jti": "test-jti"}

    app.dependency_overrides[get_current_user] = mock_user
    try:
        client = TestClient(app)
        payload = {
            "subject_id": 10009628,
            "hadm_id": 25926192,
            "discharge_summary_text": "Metformin discontinued due to lactic acidosis.",
            "reconciliation_output": _sample_reconciliation_output(),
        }

        response = client.post("/reconciliation/clinical-note-analysis", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert set(body.keys()) == {"intentional_changes", "unexplained_changes"}
        assert any(item["medication_name"] == "Metformin" for item in body["intentional_changes"])

        assert len(fake_collection.documents) == 1
        assert fake_collection.documents[0]["type"] == "clinical_note_analysis"
        assert fake_collection.documents[0]["subject_id"] == 10009628
        assert fake_collection.documents[0]["hadm_id"] == 25926192
    finally:
        app.dependency_overrides.pop(get_current_user, None)
