import uuid
from unittest.mock import patch, MagicMock

import pytest
from jose import JWTError

from app.auth.jwt import get_password_hash
from app.models.user import User


def test_init_with_hashed_password_kwarg():
    user = User(
        first_name="Test",
        last_name="User",
        email="test_hpw@example.com",
        username="test_hpw_user",
        hashed_password="already_hashed_value",
    )
    assert user.password == "already_hashed_value"


def test_update_changes_attributes_and_returns_self():
    user = User(
        first_name="Old",
        last_name="Name",
        email="update_test@example.com",
        username="update_test_user",
        password="password123",
    )
    result = user.update(first_name="New", last_name="Name2")
    assert result is user
    assert user.first_name == "New"
    assert user.last_name == "Name2"


def test_update_refreshes_updated_at():
    from datetime import datetime, timezone, timedelta

    user = User(
        first_name="A",
        last_name="B",
        email="ts_test@example.com",
        username="ts_test_user",
        password="pw",
    )
    before = datetime.now(timezone.utc) - timedelta(seconds=1)
    user.update(first_name="C")
    assert user.updated_at >= before


def test_hashed_password_property_returns_password_column():
    user = User(
        first_name="Test",
        last_name="User",
        email="hprop@example.com",
        username="hprop_user",
        password="stored_hash_value",
    )
    assert user.hashed_password == "stored_hash_value"


def test_verify_token_returns_none_when_sub_missing():
    with patch("jose.jwt.decode") as mock_decode:
        mock_decode.return_value = {"type": "access", "jti": "abc"}
        result = User.verify_token("some.token.value")
    assert result is None


def test_verify_token_returns_none_when_sub_not_valid_uuid():
    with patch("jose.jwt.decode") as mock_decode:
        mock_decode.return_value = {"sub": "not-a-valid-uuid-string"}
        result = User.verify_token("some.token.value")
    assert result is None


def test_verify_token_returns_none_when_sub_is_none_value():
    with patch("jose.jwt.decode") as mock_decode:
        mock_decode.return_value = {"sub": None}
        result = User.verify_token("some.token.value")
    assert result is None


def test_str_representation():
    user = User(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        username="alicesmith",
        password="hashed",
    )
    assert str(user) == "<User(name=Alice Smith, email=alice@example.com)>"


def test_verify_password_method_correct():
    hashed = get_password_hash("TestPass123!")
    user = User(
        first_name="A", last_name="B", email="vp@example.com",
        username="vp_user", hashed_password=hashed,
    )
    assert user.verify_password("TestPass123!") is True


def test_verify_password_method_wrong():
    hashed = get_password_hash("TestPass123!")
    user = User(
        first_name="A", last_name="B", email="vp2@example.com",
        username="vp2_user", hashed_password=hashed,
    )
    assert user.verify_password("Wrong!") is False


def test_hash_password_classmethod():
    hashed = User.hash_password("TestPass123!")
    assert isinstance(hashed, str)
    assert hashed != "TestPass123!"


def test_create_access_token():
    token = User.create_access_token({"sub": str(uuid.uuid4())})
    assert isinstance(token, str) and len(token) > 0


def test_create_refresh_token():
    token = User.create_refresh_token({"sub": str(uuid.uuid4())})
    assert isinstance(token, str) and len(token) > 0


def test_verify_token_returns_none_on_jwt_error():
    with patch("jose.jwt.decode", side_effect=JWTError("bad token")):
        result = User.verify_token("bad.token.value")
    assert result is None


def test_register_short_password_raises():
    mock_db = MagicMock()
    with pytest.raises(ValueError, match="at least 6 characters"):
        User.register(mock_db, {"password": "abc"})


def test_register_existing_user_raises():
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = User(
        first_name="X", last_name="Y", email="x@y.com", username="xy", password="existing"
    )
    with pytest.raises(ValueError, match="already exists"):
        User.register(mock_db, {
            "password": "ValidPass123", "email": "x@y.com",
            "username": "xy", "first_name": "X", "last_name": "Y",
        })


def test_register_success():
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = None
    user_data = {
        "password": "ValidPass123!", "first_name": "John", "last_name": "Doe",
        "email": "john_reg@example.com", "username": "john_reg",
    }
    user = User.register(mock_db, user_data)
    assert user.first_name == "John"
    mock_db.add.assert_called_once_with(user)


def test_authenticate_no_user_returns_none():
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = None
    result = User.authenticate(mock_db, "nonexistent", "password")
    assert result is None


def test_authenticate_wrong_password_returns_none():
    mock_db = MagicMock()
    mock_user = MagicMock()
    mock_user.verify_password.return_value = False
    mock_db.query.return_value.filter.return_value.first.return_value = mock_user
    result = User.authenticate(mock_db, "user", "wrongpass")
    assert result is None


def test_authenticate_success():
    mock_db = MagicMock()
    mock_user = MagicMock()
    mock_user.verify_password.return_value = True
    mock_user.id = uuid.uuid4()
    mock_db.query.return_value.filter.return_value.first.return_value = mock_user
    result = User.authenticate(mock_db, "user", "password")
    assert result is not None
    assert "access_token" in result
    assert "refresh_token" in result
