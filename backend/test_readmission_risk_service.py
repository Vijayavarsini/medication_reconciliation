import os

import pytest
from unittest.mock import patch

from backend.app.config import READMISSION_MODEL_DIR
from backend.app.services.readmission_risk_service import (
    _load_model_assets,
    predict_readmission_risk,
)
from backend.app.utils.data_loader import load_admissions


pytestmark = pytest.mark.skipif(
    not os.path.isdir(READMISSION_MODEL_DIR),
    reason="Readmission model artifacts not found",
)


def _sample_admission():
    admissions = load_admissions()
    row = admissions.iloc[0]
    return int(row["subject_id"]), int(row["hadm_id"])


def test_readmission_model_assets_loaded():
    model, scaler, metadata = _load_model_assets()
    assert model is not None
    assert scaler is not None
    assert "feature_names" in metadata
    assert "label_encoders" in metadata


@patch("backend.app.services.readmission_risk_service.drug_knowledge_service")
def test_predict_readmission_risk_output(mock_drug_service):
    """Test readmission prediction with mocked external services"""
    
    # Mock OpenFDA drug lookups
    mock_drug_service.get_medication_safety_profile.return_value = {
        "boxed_warning": [],
        "warnings": [],
    }
    
    subject_id, hadm_id = _sample_admission()
    result = predict_readmission_risk(subject_id, hadm_id)
    
    assert result["risk_level"] in {"Low", "Medium", "High"}
    assert 0.0 <= result["readmission_probability"] <= 1.0
    assert isinstance(result["risk_factors"], list)
    assert len(result["risk_factors"]) > 0
