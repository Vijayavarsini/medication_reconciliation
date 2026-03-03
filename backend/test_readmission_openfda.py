from backend.app.services import readmission_risk_service


def test_count_openfda_high_risk_drugs_boxed_or_warnings(monkeypatch):
    def fake_profile(drug_name, allow_live_lookup=True):
        if drug_name == "warfarin":
            return {"boxed_warning": ["boxed"], "warnings": []}
        if drug_name == "metformin":
            return {"boxed_warning": [], "warnings": ["warning text"]}
        return {"boxed_warning": [], "warnings": []}

    monkeypatch.setattr(
        readmission_risk_service.drug_knowledge_service,
        "get_medication_safety_profile",
        fake_profile,
    )

    count = readmission_risk_service._count_openfda_high_risk_drugs(
        ["warfarin", "metformin", "aspirin"]
    )

    assert count == 2


def test_count_openfda_high_risk_drugs_handles_lookup_errors(monkeypatch):
    def fake_profile(drug_name, allow_live_lookup=True):
        if drug_name == "bad_drug":
            raise RuntimeError("OpenFDA unavailable")
        return {"boxed_warning": [], "warnings": []}

    monkeypatch.setattr(
        readmission_risk_service.drug_knowledge_service,
        "get_medication_safety_profile",
        fake_profile,
    )

    count = readmission_risk_service._count_openfda_high_risk_drugs(
        ["bad_drug", "aspirin"]
    )

    assert count == 0
