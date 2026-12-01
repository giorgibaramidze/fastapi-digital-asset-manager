import os
import uuid

os.environ.setdefault("SECRET_KEY", "test_secret_key_at_least_32_chars_long")

import jwt
import pytest

from app.core.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_remaining_ttl,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify() -> None:
    hashed = hash_password("StrongPass123!")

    assert hashed != "StrongPass123!"
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_access_token_roundtrip() -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id)

    payload = decode_token(token, expected_type=TokenType.ACCESS)

    assert payload.sub == str(user_id)
    assert payload.type == TokenType.ACCESS
    assert get_remaining_ttl(payload) > 0


def test_decode_token_rejects_wrong_token_type() -> None:
    refresh_token = create_refresh_token(uuid.uuid4())

    # Refresh token must NOT pass validation when an access token is expected
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(refresh_token, expected_type=TokenType.ACCESS)