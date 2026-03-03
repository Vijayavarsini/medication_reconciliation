from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.auth.dependencies import get_current_user


def test_nlp_explanation_rewrite_endpoint_success(monkeypatch):
    from backend.app.routers import nlp as nlp_router

    def fake_generate_rewritten_explanation(normalized_explanation, target_role, style_constraints):
        return {
            "rewritten_explanation": "Your care team is checking a possible medicine safety issue.",
            "target_role": target_role,
            "applied_style_constraints": style_constraints,
            "prompt_used": "mock_prompt",
            "masked_clinical_logic_applied": True,
        }

    monkeypatch.setattr(
        nlp_router,
        "generate_rewritten_explanation",
        fake_generate_rewritten_explanation,
    )

    def mock_user():
        return {"username": "test_doctor", "role": "doctor", "sid": "test-session", "jti": "test-jti"}

    app.dependency_overrides[get_current_user] = mock_user
    try:
        client = TestClient(app)
        payload = {
            "normalized_explanation": "High-risk interaction identified between warfarin and heparin.",
            "target_role": "patient",
            "style_constraints": ["plain language", "max 2 sentences"],
        }

        response = client.post("/nlp/explanation-rewrite", json=payload)
        assert response.status_code == 200

        body = response.json()
        assert set(body.keys()) == {
            "rewritten_explanation",
            "target_role",
            "applied_style_constraints",
            "prompt_used",
            "masked_clinical_logic_applied",
        }
        assert body["target_role"] == "patient"
        assert body["masked_clinical_logic_applied"] is True
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_nlp_explanation_rewrite_endpoint_model_missing(monkeypatch):
    from backend.app.routers import nlp as nlp_router

    def raise_model_missing(normalized_explanation, target_role, style_constraints):
        raise FileNotFoundError("Fine-tuned model directory not found")

    monkeypatch.setattr(
        nlp_router,
        "generate_rewritten_explanation",
        raise_model_missing,
    )

    def mock_user():
        return {"username": "test_doctor", "role": "doctor", "sid": "test-session", "jti": "test-jti"}

    app.dependency_overrides[get_current_user] = mock_user
    try:
        client = TestClient(app)
        payload = {
            "normalized_explanation": "Dose discrepancy detected.",
            "target_role": "doctor",
            "style_constraints": ["brief"],
        }

        response = client.post("/nlp/explanation-rewrite", json=payload)
        assert response.status_code == 503
        assert "Fine-tuned model directory not found" in response.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)
