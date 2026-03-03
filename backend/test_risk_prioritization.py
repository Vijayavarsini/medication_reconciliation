import asyncio
from datetime import datetime, timedelta

import pandas as pd

from backend.app.services.risk_prioritization_service import (
    apply_alert_controls,
    run_risk_prioritization_engine,
)


class FakeInsertResult:
    inserted_id = "fake-id"


class FakeCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)
        return FakeInsertResult()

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

        matches.sort(key=lambda item: item.get("created_at", datetime.min), reverse=True)
        return matches[0]


def test_run_risk_prioritization_engine_high():
    result = run_risk_prioritization_engine(
        discrepancies={"changes": {"stopped": ["A"], "started": ["B"], "modified": ["C"]}},
        interaction_severity="high",
        context_verification_output={
            "intentional_changes": [],
            "unexplained_changes": [{"medication_name": "A"}, {"medication_name": "B"}],
        },
    )

    assert result["alert_level"] == "high"
    assert result["recommended_action"] == "immediate_alert"
    assert "Interaction severity is high" in result["explanation"]


def test_apply_alert_controls_throttle_then_duplicate():
    async def run_case():
        collection = FakeCollection()
        risk_alert = {
            "alert_level": "high",
            "message": "Immediate clinical review required for medication safety risk.",
            "explanation": "test explanation",
            "recommended_action": "immediate_alert",
        }

        first_alert, first_meta = await apply_alert_controls(
            alerts_collection=collection,
            subject_id=10009628,
            hadm_id=25926192,
            risk_alert=risk_alert,
            throttle_minutes=60,
        )
        assert first_meta["suppressed"] is False
        assert first_alert["recommended_action"] == "immediate_alert"

        await collection.insert_one(
            {
                "type": "risk_prioritization_alert",
                "subject_id": 10009628,
                "hadm_id": 25926192,
                "dedupe_key": first_meta["dedupe_key"],
                "created_at": datetime.utcnow(),
            }
        )

        throttled_alert, throttled_meta = await apply_alert_controls(
            alerts_collection=collection,
            subject_id=10009628,
            hadm_id=25926192,
            risk_alert=risk_alert,
            throttle_minutes=60,
        )
        assert throttled_meta["suppressed"] is True
        assert throttled_meta["suppression_reason"] == "throttled"
        assert throttled_alert["recommended_action"] == "log_only"

        collection.documents[0]["created_at"] = datetime.utcnow() - timedelta(hours=2)
        duplicate_alert, duplicate_meta = await apply_alert_controls(
            alerts_collection=collection,
            subject_id=10009628,
            hadm_id=25926192,
            risk_alert=risk_alert,
            throttle_minutes=60,
        )
        assert duplicate_meta["suppressed"] is True
        assert duplicate_meta["suppression_reason"] == "duplicate"
        assert duplicate_alert["recommended_action"] == "log_only"

    asyncio.run(run_case())


def test_admission_flow_applies_risk_prioritization_and_logs(monkeypatch):
    from backend.app.services import admission_service

    admissions_df = pd.DataFrame(
        [
            {"subject_id": 10009628, "hadm_id": 20000001, "admittime": "2153-01-01 10:00:00"},
            {"subject_id": 10009628, "hadm_id": 25926192, "admittime": "2153-09-17 17:08:00"},
        ]
    )
    prescriptions_df = pd.DataFrame(
        [
            {"hadm_id": 20000001, "drug": "Warfarin"},
            {"hadm_id": 25926192, "drug": "Warfarin"},
            {"hadm_id": 25926192, "drug": "Heparin"},
        ]
    )
    patients_df = pd.DataFrame([
        {"subject_id": 10009628, "anchor_age": 72}
    ])

    monkeypatch.setattr(admission_service, "load_admissions", lambda: admissions_df)
    monkeypatch.setattr(admission_service, "load_prescriptions", lambda: prescriptions_df)
    monkeypatch.setattr(admission_service, "load_patients", lambda: patients_df)

    monkeypatch.setattr(
        admission_service,
        "reconcile_medications",
        lambda current_meds, previous_meds: {
            "stopped": ["METFORMIN"],
            "started": ["HEPARIN"],
            "continued": ["WARFARIN"],
            "cleaned_medications": ["WARFARIN", "HEPARIN"],
        },
    )
    monkeypatch.setattr(admission_service, "detect_therapeutic_duplications", lambda meds: [])
    monkeypatch.setattr(admission_service, "detect_duplicate_therapy", lambda meds: [])
    monkeypatch.setattr(
        admission_service,
        "_check_ddi_pair_openfda",
        lambda drug_a, drug_b, **kwargs: {
            "drug_a": drug_a,
            "drug_b": drug_b,
            "risk": "High",
            "source": "test",
        },
    )
    monkeypatch.setattr(
        admission_service,
        "compute_risk_score",
        lambda age, medications, duplicate_count, **kwargs: {
            "level": "High",
            "score": 10,
            "factors": ["Test factor"],
        },
    )

    fake_reconciliation = FakeCollection()
    fake_audit = FakeCollection()
    fake_interactions = FakeCollection()
    monkeypatch.setattr(admission_service, "reconciliation_collection", fake_reconciliation)
    monkeypatch.setattr(admission_service, "audit_collection", fake_audit)
    monkeypatch.setattr(admission_service, "interaction_alerts_collection", fake_interactions)

    audit_events = []

    async def fake_log_event(**kwargs):
        audit_events.append(kwargs)

    monkeypatch.setattr(admission_service.audit_service, "log_event", fake_log_event)

    async def run_flow():
        first = await admission_service.get_reconciliation_for_admission(10009628, 25926192, persist=True)
        second = await admission_service.get_reconciliation_for_admission(10009628, 25926192, persist=True)
        return first, second

    first_result, second_result = asyncio.run(run_flow())

    assert first_result["risk_prioritization"]["alert_level"] == "high"
    assert first_result["risk_prioritization"]["recommended_action"] == "immediate_alert"

    assert second_result["risk_prioritization"]["recommended_action"] == "log_only"
    assert second_result["risk_prioritization"]["message"] == "Alert suppressed to reduce fatigue."

    assert len(fake_interactions.documents) == 2
    assert fake_interactions.documents[0]["type"] == "risk_prioritization_alert"
    assert fake_interactions.documents[1]["suppressed"] is True

    event_types = [event["event_type"] for event in audit_events]
    assert "RISK_ALERT_EMITTED" in event_types
    assert "RISK_ALERT_SUPPRESSED" in event_types


def test_cached_reconciliation_sanitizes_artifact_medications(monkeypatch):
    from backend.app.services import admission_service

    class FakeCachedReconciliationCollection:
        def __init__(self):
            self.document = {
                "type": "admission_reconciliation",
                "subject_id": 10009628,
                "current_hadm_id": 25926192,
                "reconciled_medications": ["BAG", "WARFARIN", "Tylenol syringe"],
                "duplicate_alerts": [],
                "readmission_risk": {"risk_level": "Low", "readmission_probability": 0.0, "risk_factors": []},
                "updated_at": datetime.utcnow(),
            }
            self.updated_payloads = []

        async def find_one(self, query, sort=None):
            if (
                self.document.get("type") == query.get("type")
                and self.document.get("subject_id") == query.get("subject_id")
                and self.document.get("current_hadm_id") == query.get("current_hadm_id")
            ):
                return dict(self.document)
            return None

        async def update_one(self, query, update, upsert=False):
            self.updated_payloads.append({"query": query, "update": update, "upsert": upsert})
            set_payload = update.get("$set", {})
            self.document.update(set_payload)

    fake_reconciliation = FakeCachedReconciliationCollection()
    monkeypatch.setattr(admission_service, "reconciliation_collection", fake_reconciliation)

    empty_prescriptions = pd.DataFrame(columns=["hadm_id", "starttime", "stoptime", "drug"])
    monkeypatch.setattr(admission_service, "load_prescriptions", lambda: empty_prescriptions)

    async def run_flow():
        return await admission_service.get_reconciliation_for_admission(
            10009628,
            25926192,
            persist=True,
        )

    result = asyncio.run(run_flow())

    assert "BAG" not in result["reconciled_medications"]
    assert "WARFARIN" in result["reconciled_medications"]
    assert "ACETAMINOPHEN" in result["reconciled_medications"]
    assert fake_reconciliation.updated_payloads