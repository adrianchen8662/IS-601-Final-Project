
from datetime import timedelta
from uuid import uuid4

import pytest
from jose import jwt

from app.auth.jwt import create_token, verify_password, get_password_hash
from app.core.config import get_settings
from app.schemas.token import TokenType

settings = get_settings()


def test_create_token_with_expires_delta():
    user_id = str(uuid4())
    token = create_token(user_id, TokenType.ACCESS, expires_delta=timedelta(hours=2))

    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["sub"] == user_id
    assert payload["type"] == TokenType.ACCESS.value


def test_create_token_with_uuid_user_id():
    user_id = uuid4()
    token = create_token(user_id, TokenType.ACCESS)

    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["sub"] == str(user_id)


def test_create_refresh_token_with_expires_delta():
    user_id = str(uuid4())
    token = create_token(user_id, TokenType.REFRESH, expires_delta=timedelta(days=1))

    payload = jwt.decode(
        token,
        settings.JWT_REFRESH_SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["sub"] == user_id
    assert payload["type"] == TokenType.REFRESH.value


def test_create_token_uuid_with_expires_delta():
    user_id = uuid4()
    token = create_token(user_id, TokenType.ACCESS, expires_delta=timedelta(minutes=5))

    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["sub"] == str(user_id)


def test_create_refresh_token_no_expires_delta():
    user_id = str(uuid4())
    token = create_token(user_id, TokenType.REFRESH)

    payload = jwt.decode(
        token,
        settings.JWT_REFRESH_SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["sub"] == user_id
    assert payload["type"] == TokenType.REFRESH.value


def test_verify_password_correct():
    hashed = get_password_hash("TestPass123!")
    assert verify_password("TestPass123!", hashed) is True


def test_verify_password_wrong():
    hashed = get_password_hash("TestPass123!")
    assert verify_password("WrongPass!", hashed) is False


def test_get_password_hash_returns_hash():
    hashed = get_password_hash("TestPass123!")
    assert isinstance(hashed, str)
    assert hashed != "TestPass123!"
    assert len(hashed) > 0
