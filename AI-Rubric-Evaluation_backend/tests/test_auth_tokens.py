from datetime import datetime, timedelta, timezone

import jwt
import pytest

import auth


TEST_SECRET = "test-only-secret-key-for-jwt-validation-123456789"


def test_valid_jwt_token_is_decoded(monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", TEST_SECRET)

    token = auth.create_access_token(user_id=10, role="student")
    payload = auth.decode_access_token(token)

    assert payload["sub"] == "10"
    assert payload["role"] == "student"
    assert "exp" in payload


def test_expired_jwt_token_is_rejected(monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", TEST_SECRET)

    token = jwt.encode(
        {
            "sub": "10",
            "role": "student",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        TEST_SECRET,
        algorithm=auth.ALGORITHM,
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        auth.decode_access_token(token)


def test_jwt_signed_with_wrong_secret_is_rejected(monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", TEST_SECRET)

    token = jwt.encode(
        {
            "sub": "10",
            "role": "student",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "different-test-secret-key-for-jwt-validation-987654321",
        algorithm=auth.ALGORITHM,
    )

    with pytest.raises(jwt.InvalidSignatureError):
        auth.decode_access_token(token)
