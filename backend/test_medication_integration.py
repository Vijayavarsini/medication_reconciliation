from datetime import datetime

import pytest
from pydantic import ValidationError

from backend.app.schemas.medication_integration import MedicationPayload
from backend.app.services.medication_integration_service import (
    build_dedupe_hash,
    build_medication_document,
)


def test_medication_payload_validation_required_fields():
    payload = MedicationPayload(
        drug_name="Aspirin",
        dosage="81 mg",
        frequency="Once daily",
        source="admission",
        timestamp=datetime(2026, 2, 19, 10, 0, 0),
        patient_id="10009628",
    )

    assert payload.drug_name == "Aspirin"
    assert payload.source == "admission"


def test_medication_payload_rejects_blank_drug_name():
    with pytest.raises(ValidationError):
        MedicationPayload(
            drug_name="   ",
            dosage="81 mg",
            frequency="Once daily",
            source="admission",
            timestamp=datetime(2026, 2, 19, 10, 0, 0),
            patient_id="10009628",
        )


def test_dedupe_hash_same_day_same_key_equal():
    ts_a = datetime(2026, 2, 19, 8, 0, 0)
    ts_b = datetime(2026, 2, 19, 20, 0, 0)

    key_a = build_dedupe_hash(
        patient_id="10009628",
        drug_name="Lisinopril",
        dosage="10 mg",
        frequency="Once daily",
        source="admission",
        timestamp=ts_a,
    )
    key_b = build_dedupe_hash(
        patient_id="10009628",
        drug_name="lisinopril",
        dosage="10 mg",
        frequency="once daily",
        source="admission",
        timestamp=ts_b,
    )

    assert key_a == key_b


def test_build_medication_document_enforces_source():
    payload = {
        "drug_name": "Lisinopril",
        "dosage": "10 mg",
        "frequency": "Once daily",
        "source": "pharmacy",
        "timestamp": datetime(2026, 2, 19, 9, 30, 0),
        "patient_id": "10009628",
    }

    with pytest.raises(ValueError):
        build_medication_document(payload, expected_source="admission")
