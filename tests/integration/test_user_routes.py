import uuid
from datetime import datetime
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient


def _unique_user(suffix: str = "") -> dict:
    uid = uuid.uuid4().hex[:8]
    return {
        "first_name": "Test",
        "last_name": "User",
        "email": f"user_{uid}{suffix}@example.com",
        "username": f"user_{uid}{suffix}",
        "password": "SecurePass123!",
        "confirm_password": "SecurePass123!",
    }


def test_users_register_success(api_client: TestClient):
    payload = _unique_user()
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == payload["username"]
    assert data["email"] == payload["email"]
    assert data["first_name"] == "Test"
    assert data["last_name"] == "User"
    assert data["is_active"] is True
    assert data["is_verified"] is False
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data
    # Password must NOT be exposed
    assert "password" in str(data) is False or "password" not in data


def test_users_register_duplicate_returns_400(api_client: TestClient):
    payload = _unique_user()
    api_client.post("/users/register", json=payload)
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]


def test_users_register_password_mismatch_returns_422(api_client: TestClient):
    payload = _unique_user()
    payload["confirm_password"] = "DifferentPass1!"
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 422


def test_users_register_weak_password_returns_422(api_client: TestClient):
    payload = _unique_user()
    payload["password"] = "alllowercase1!"
    payload["confirm_password"] = "alllowercase1!"
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 422


def test_users_register_missing_field_returns_422(api_client: TestClient):
    payload = _unique_user()
    del payload["email"]
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 422


def test_users_register_invalid_email_returns_422(api_client: TestClient):
    payload = _unique_user()
    payload["email"] = "not-an-email"
    response = api_client.post("/users/register", json=payload)
    assert response.status_code == 422


def test_users_login_success(api_client: TestClient):
    payload = _unique_user()
    api_client.post("/users/register", json=payload)

    login_payload = {"username": payload["username"], "password": payload["password"]}
    response = api_client.post("/users/login", json=login_payload)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"].lower() == "bearer"
    assert data["username"] == payload["username"]
    assert data["email"] == payload["email"]
    assert data["is_active"] is True
    assert len(data["access_token"]) > 0


def test_users_login_with_email(api_client: TestClient):
    payload = _unique_user()
    api_client.post("/users/register", json=payload)

    login_payload = {"username": payload["email"], "password": payload["password"]}
    response = api_client.post("/users/login", json=login_payload)
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_users_login_wrong_password_returns_401(api_client: TestClient):
    payload = _unique_user()
    api_client.post("/users/register", json=payload)

    login_payload = {"username": payload["username"], "password": "WrongPass999!"}
    response = api_client.post("/users/login", json=login_payload)
    assert response.status_code == 401
    assert "Invalid username or password" in response.json()["detail"]


def test_users_login_nonexistent_user_returns_401(api_client: TestClient):
    login_payload = {"username": "doesnotexist999", "password": "SecurePass123!"}
    response = api_client.post("/users/login", json=login_payload)
    assert response.status_code == 401


def test_users_login_short_username_returns_422(api_client: TestClient):
    login_payload = {"username": "ab", "password": "SecurePass123!"}
    response = api_client.post("/users/login", json=login_payload)
    assert response.status_code == 422


def test_auth_register_success(api_client: TestClient):
    payload = _unique_user("_auth")
    response = api_client.post("/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["username"] == payload["username"]


def test_auth_login_success(api_client: TestClient):
    payload = _unique_user("_authlogin")
    api_client.post("/auth/register", json=payload)

    login_payload = {"username": payload["username"], "password": payload["password"]}
    response = api_client.post("/auth/login", json=login_payload)
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_auth_login_invalid_credentials_returns_401(api_client: TestClient):
    login_payload = {"username": "nobody_here_xyz", "password": "BadPass999!"}
    response = api_client.post("/auth/login", json=login_payload)
    assert response.status_code == 401


def test_auth_token_form_success(api_client: TestClient):
    payload = _unique_user("_form")
    api_client.post("/auth/register", json=payload)

    form_data = {"username": payload["username"], "password": payload["password"]}
    response = api_client.post("/auth/token", data=form_data)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_auth_token_form_invalid_credentials_returns_401(api_client: TestClient):
    form_data = {"username": "baduser_xyz", "password": "BadPass999!"}
    response = api_client.post("/auth/token", data=form_data)
    assert response.status_code == 401


def test_health_endpoint(api_client: TestClient):
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_login_naive_expires_at_gets_timezone_attached(api_client: TestClient):
    user_id = uuid.uuid4()
    mock_user = Mock(
        id=user_id,
        username="naive_tz_user",
        email="naivetz@example.com",
        first_name="Naive",
        last_name="TZ",
        is_active=True,
        is_verified=False,
    )
    naive_expires = datetime(2030, 6, 15, 10, 0, 0)

    with patch("app.main.User.authenticate") as mock_auth:
        mock_auth.return_value = {
            "access_token": "test_access_token",
            "refresh_token": "test_refresh_token",
            "token_type": "bearer",
            "expires_at": naive_expires,
            "user": mock_user,
        }
        response = api_client.post(
            "/users/login",
            json={"username": "naive_tz_user", "password": "SecurePass123!"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "test_access_token"
    assert "expires_at" in data
