from backend.app.services import ddi_service


def test_detect_ddi_returns_alerts_with_interactions(monkeypatch):
    def fake_profile(drug_name):
        return {
            "drug_interactions": [f"Interaction noted for {drug_name}"],
            "boxed_warning": ["BBW"] if drug_name == "HEPARIN" else [],
        }

    monkeypatch.setattr(ddi_service.drug_knowledge_service, "get_medication_safety_profile", fake_profile)

    alerts = ddi_service.detect_ddi(["Heparin", "Aspirin"])

    assert len(alerts) == 2
    assert all(alert.get("source") == "OpenFDA" for alert in alerts)
    assert all(alert.get("risk") in {"High", "Medium"} for alert in alerts)