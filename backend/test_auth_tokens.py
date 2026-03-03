from backend.app.auth.jwt_handler import create_access_token, create_refresh_token, decode_token


def test_access_token_contains_required_claims():
    token = create_access_token({"sub": "alice", "role": "doctor", "sid": "session-1"})
    payload = decode_token(token)

    assert payload is not None
    assert payload["sub"] == "alice"
    assert payload["role"] == "doctor"
    assert payload["sid"] == "session-1"
    assert payload["type"] == "access"
    assert "jti" in payload


def test_refresh_token_contains_required_claims():
    token = create_refresh_token({"sub": "bob", "role": "pharmacist", "sid": "session-2"})
    payload = decode_token(token)

    assert payload is not None
    assert payload["sub"] == "bob"
    assert payload["role"] == "pharmacist"
    assert payload["sid"] == "session-2"
    assert payload["type"] == "refresh"
    assert "jti" in payload


def test_decode_token_returns_none_for_invalid_token():
    assert decode_token("invalid.jwt.token") is None
