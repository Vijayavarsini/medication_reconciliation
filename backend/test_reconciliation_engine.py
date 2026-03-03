from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth.dependencies import get_current_user
from backend.app.services.reconciliation_service import reconcile_medications, run_reconciliation_engine


class FakeInsertResult:
    inserted_id = "fake-log-id"


class FakeReconciliationCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)
        return FakeInsertResult()


def test_run_reconciliation_engine_detects_all_categories():
    pre_transition = [
        {"name": "Lisinopril", "dose": "10 mg", "frequency": "daily", "is_chronic": True},
        {"name": "Metformin", "dose": "500 mg", "frequency": "BID", "is_chronic": True},
        {"name": "Vitamin D", "dose": "1000 IU", "frequency": "daily", "is_chronic": False},
    ]
    post_transition = [
        {"name": "Lisinopril", "dose": "20 mg", "frequency": "daily", "is_chronic": True},
        {"name": "Aspirin", "dose": "81 mg", "frequency": "daily", "is_chronic": False},
        {"name": "Vitamin D", "dose": "1000 IU", "frequency": "daily", "is_chronic": False},
    ]

    report = run_reconciliation_engine(pre_transition=pre_transition, post_transition=post_transition)

    assert len(report["missing"]) == 1
    assert report["missing"][0]["name"] == "Metformin"

    assert len(report["added"]) == 1
    assert report["added"][0]["name"] == "Aspirin"

    assert len(report["modified"]) == 1
    assert report["modified"][0]["name"] == "Lisinopril"
    assert report["modified"][0]["pre_dose"] == "10 mg"
    assert report["modified"][0]["post_dose"] == "20 mg"

    assert len(report["unchanged"]) == 1
    assert report["unchanged"][0]["name"] == "Vitamin D"


def test_run_reconciliation_engine_missing_only_chronic():
    pre_transition = [
        {"name": "Cetirizine", "dose": "10 mg", "frequency": "daily", "is_chronic": False},
    ]
    post_transition = []

    report = run_reconciliation_engine(pre_transition=pre_transition, post_transition=post_transition)

    assert report["missing"] == []
    assert report["added"] == []
    assert report["modified"] == []
    assert report["unchanged"] == []


def test_reconcile_medications_excludes_non_medication_items():
    report = reconcile_medications(
        current_meds=["Acetaminophen", "Tylenol syringe", "BAG", "Syringe", "Sterile Water"],
        previous_meds=["Acetaminophen", "Syringe"],
    )

    assert report["cleaned_medications"] == ["ACETAMINOPHEN"]
    assert report["continued"] == ["ACETAMINOPHEN"]
    assert report["started"] == []
    assert report["stopped"] == []


def test_reconcile_medications_mixed_artifact_string_can_start_medication():
    report = reconcile_medications(
        current_meds=["Tylenol syringe"],
        previous_meds=[],
    )

    assert report["cleaned_medications"] == ["ACETAMINOPHEN"]
    assert report["started"] == ["ACETAMINOPHEN"]
    assert report["continued"] == []
    assert report["stopped"] == []


def test_reconciliation_engine_endpoint_logs_and_returns_report(monkeypatch):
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
            "pre_transition": [
                {"name": "Lisinopril", "dose": "10 mg", "frequency": "daily", "is_chronic": True},
            ],
            "post_transition": [
                {"name": "Lisinopril", "dose": "10 mg", "frequency": "daily", "is_chronic": True},
                {"name": "Atorvastatin", "dose": "40 mg", "frequency": "nightly", "is_chronic": True},
            ],
        }

        response = client.post("/reconciliation/engine", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert set(body.keys()) == {"missing", "added", "modified", "unchanged"}
        assert len(body["added"]) == 1
        assert body["added"][0]["name"] == "Atorvastatin"
        assert body["missing"] == []
        assert body["modified"] == []
        assert len(body["unchanged"]) == 1

        assert len(fake_collection.documents) == 1
        log_entry = fake_collection.documents[0]
        assert log_entry["type"] == "engine_reconciliation"
        assert log_entry["subject_id"] == 10009628
        assert log_entry["hadm_id"] == 25926192
    finally:
        app.dependency_overrides.pop(get_current_user, None)
