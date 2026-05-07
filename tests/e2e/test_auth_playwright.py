import uuid
import pytest
from playwright.sync_api import Page


def _base(fastapi_server: str) -> str:
    return fastapi_server.rstrip("/")


def _unique_user() -> dict:
    uid = uuid.uuid4().hex[:8]
    return {
        "username": f"playwright_{uid}",
        "email": f"playwright_{uid}@example.com",
        "first_name": "Playwright",
        "last_name": "Tester",
        "password": "SecurePass123!",
        "confirm_password": "SecurePass123!",
    }


# ---------------------------------------------------------------------------
# Positive: successful registration
# ---------------------------------------------------------------------------
@pytest.mark.e2e
def test_register_success(page: Page, fastapi_server: str):
    user = _unique_user()
    page.goto(f"{_base(fastapi_server)}/register")

    page.fill("#username", user["username"])
    page.fill("#email", user["email"])
    page.fill("#first_name", user["first_name"])
    page.fill("#last_name", user["last_name"])
    page.fill("#password", user["password"])
    page.fill("#confirm_password", user["confirm_password"])
    page.click("button[type='submit']")

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    success_text = page.inner_text("#successMessage")
    assert "success" in success_text.lower(), f"Unexpected message: {success_text}"


# ---------------------------------------------------------------------------
# Positive: successful login
# ---------------------------------------------------------------------------
@pytest.mark.e2e
def test_login_success(page: Page, fastapi_server: str):
    import requests

    user = _unique_user()
    base = _base(fastapi_server)

    # Register the user via API so we can log in via the UI
    resp = requests.post(f"{base}/auth/register", json=user)
    assert resp.status_code == 201, f"Setup registration failed: {resp.text}"

    page.goto(f"{base}/login")
    page.fill("#username", user["username"])
    page.fill("#password", user["password"])
    page.click("button[type='submit']")

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    success_text = page.inner_text("#successMessage")
    assert "success" in success_text.lower(), f"Unexpected message: {success_text}"


# ---------------------------------------------------------------------------
# Negative: registration with a short/weak password shows error
# ---------------------------------------------------------------------------
@pytest.mark.e2e
def test_register_short_password_shows_error(page: Page, fastapi_server: str):
    uid = uuid.uuid4().hex[:8]
    page.goto(f"{_base(fastapi_server)}/register")

    page.fill("#username", f"badpass_{uid}")
    page.fill("#email", f"badpass_{uid}@example.com")
    page.fill("#first_name", "Bad")
    page.fill("#last_name", "Pass")
    page.fill("#password", "short")
    page.fill("#confirm_password", "short")
    page.click("button[type='submit']")

    # Client-side validation fires before submit; error alert should appear
    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage")
    assert error_text, "Expected an error message but got empty string"


# ---------------------------------------------------------------------------
# Negative: login with wrong password shows error
# ---------------------------------------------------------------------------
@pytest.mark.e2e
def test_login_wrong_password_shows_error(page: Page, fastapi_server: str):
    import requests

    user = _unique_user()
    base = _base(fastapi_server)

    # Register the user via API
    resp = requests.post(f"{base}/auth/register", json=user)
    assert resp.status_code == 201, f"Setup registration failed: {resp.text}"

    page.goto(f"{base}/login")
    page.fill("#username", user["username"])
    page.fill("#password", "WrongPassword999!")
    page.click("button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage")
    assert error_text, "Expected an error message but got empty string"
