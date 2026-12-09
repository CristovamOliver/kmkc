from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("SenhaForte@2026")
    assert hashed != "SenhaForte@2026"
    assert verify_password("SenhaForte@2026", hashed) is True
    assert verify_password("SenhaErrada", hashed) is False


def test_jwt_access_token_roundtrip() -> None:
    user_id = uuid4()
    token, expires_in = create_access_token(
        subject=user_id,
        role="admin",
    )
    assert expires_in == 15 * 60
    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "admin"
    assert payload["iss"] == "kmkc-notas-api"
    assert payload["aud"] == "kmkc-notas-portal"
    assert payload["jti"]
    assert "permissions" not in payload


def test_expired_jwt_raises_error() -> None:
    token, _ = create_access_token(
        subject=uuid4(),
        role="user",
        expires_delta=timedelta(seconds=-10),
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_opaque_token_hash_deterministic() -> None:
    raw = generate_opaque_token()
    assert len(hash_token(raw)) == 64
    assert hash_token(raw) == hash_token(raw)


def test_production_rejects_default_or_short_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production")
    with pytest.raises(ValidationError):
        Settings(environment="staging")
    with pytest.raises(ValidationError):
        Settings(environment="production", jwt_secret_key="too-short")
    prod = Settings(environment="production", jwt_secret_key="a" * 32)
    assert prod.environment == "production"
    staging = Settings(environment="staging", jwt_secret_key="b" * 32)
    assert staging.environment == "staging"
