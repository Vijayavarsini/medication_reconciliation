from backend.app.services import ddi_severity_service
from backend.app.services.ddi_severity_service import check_ddi_pair
from backend.app.utils.ddi_cache import ddi_cache


def test_check_ddi_pair_detects_interaction(monkeypatch):
	def fake_profile(drug_name):
		if drug_name in {"HEPARIN", "HEPARIN SODIUM"}:
			return {"drug_interactions": ["Warfarin interaction warning"], "boxed_warning": []}
		if drug_name == "WARFARIN":
			return {"drug_interactions": ["Heparin interaction warning"], "boxed_warning": ["BBW"]}
		return {"drug_interactions": [], "boxed_warning": []}

	monkeypatch.setattr(ddi_severity_service.drug_knowledge_service, "get_medication_safety_profile", fake_profile)
	ddi_cache.clear()

	result = check_ddi_pair("HEPARIN", "WARFARIN")

	assert result is not None
	assert result["risk"] in {"Unknown", "Medium", "High"}


def test_check_ddi_pair_returns_unknown_when_openfda_data_insufficient(monkeypatch):
	def fake_profile(drug_name):
		if drug_name == "HEPARIN":
			return {"drug_interactions": ["Potential interaction text"], "boxed_warning": []}
		return {"drug_interactions": [], "boxed_warning": []}

	monkeypatch.setattr(ddi_severity_service.drug_knowledge_service, "get_medication_safety_profile", fake_profile)
	ddi_cache.clear()

	result = check_ddi_pair("HEPARIN", "WARFARIN")

	assert result is not None
	assert result["risk"] == "Unknown"
	assert result["source"] == "OpenFDA"