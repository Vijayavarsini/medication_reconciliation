from backend.app.utils.drug_normalizer import normalize_drug_name


def test_normalize_brand_to_generic():
    result = normalize_drug_name("Tylenol 500mg")
    assert result["standardized_name"] == "ACETAMINOPHEN"
    assert result["active_ingredient"] == "ACETAMINOPHEN"
    assert 0.9 <= result["matched_confidence"] <= 1.0


def test_normalize_abbreviation():
    result = normalize_drug_name("APAP")
    assert result["standardized_name"] == "ACETAMINOPHEN"
    assert 0.9 <= result["matched_confidence"] <= 1.0


def test_fallback_returns_cleaned_input_when_unmatched(monkeypatch):
    def fake_get(*args, **kwargs):
        raise RuntimeError("network unavailable")

    monkeypatch.setattr("backend.app.utils.drug_normalizer.requests.get", fake_get)

    result = normalize_drug_name("unknown-xyz-drug")
    assert result["standardized_name"] == "UNKNOWN XYZ DRUG"
    assert result["active_ingredient"] == "UNKNOWN XYZ DRUG"
    assert 0.0 <= result["matched_confidence"] < 0.5


def test_non_medication_terms_are_excluded_from_normalization():
    for raw_value in ["BAG", "Syringe", "STERILE WATER", "sterile water for injection"]:
        result = normalize_drug_name(raw_value)
        assert result["standardized_name"] == ""
        assert result["active_ingredient"] == ""
        assert result["matched_confidence"] == 0.0


def test_artifact_tokens_are_removed_but_medication_is_kept():
    result = normalize_drug_name("Tylenol 500mg syringe")
    assert result["standardized_name"] == "ACETAMINOPHEN"
    assert result["active_ingredient"] == "ACETAMINOPHEN"
    assert 0.9 <= result["matched_confidence"] <= 1.0
