"""
Playwright E2E tests for Calculation BREAD operations via the dashboard UI.

Covers:
  Positive scenarios – Browse, Read, Edit, Add, Delete
  Negative scenarios – invalid inputs, unauthorised access, error responses
"""
import uuid
import requests
import pytest
from playwright.sync_api import Page


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _base(fastapi_server: str) -> str:
    return fastapi_server.rstrip("/")


def _unique_user() -> dict:
    uid = uuid.uuid4().hex[:8]
    return {
        "username": f"calc_pw_{uid}",
        "email": f"calc_pw_{uid}@example.com",
        "first_name": "CalcTest",
        "last_name": "User",
        "password": "SecurePass123!",
        "confirm_password": "SecurePass123!",
    }


def _register_and_get_token(base: str, user: dict) -> str:
    """Register a user and return their access token."""
    resp = requests.post(f"{base}/auth/register", json=user)
    assert resp.status_code == 201, f"Registration failed: {resp.text}"
    login_resp = requests.post(
        f"{base}/auth/login",
        json={"username": user["username"], "password": user["password"]},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    return login_resp.json()["access_token"]


def _goto_dashboard(page: Page, base: str, token: str, username: str) -> None:
    """Navigate to the dashboard with a valid token already in localStorage."""
    # Visit a minimal page first so we can write localStorage on the origin
    page.goto(f"{base}/login")
    page.evaluate(
        f"""() => {{
            localStorage.setItem('access_token', '{token}');
            localStorage.setItem('username', '{username}');
        }}"""
    )
    page.goto(f"{base}/dashboard")
    page.wait_for_selector("#calculationsTable", timeout=8000)


def _create_calculation_via_api(base: str, token: str, calc_type: str, inputs: list) -> dict:
    """Create a calculation directly via the API and return the response JSON."""
    resp = requests.post(
        f"{base}/calculations",
        json={"type": calc_type, "inputs": inputs},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, f"API calc creation failed: {resp.text}"
    return resp.json()


# ===========================================================================
# POSITIVE SCENARIOS
# ===========================================================================


@pytest.mark.e2e
def test_browse_empty_state(page: Page, fastapi_server: str):
    """Browse: new user sees the empty-state message in the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    empty_msg = page.locator("#calculationsTable td").first
    empty_msg.wait_for(timeout=5000)
    assert "no calculations" in empty_msg.inner_text().lower()


@pytest.mark.e2e
def test_add_calculation_appears_in_table(page: Page, fastapi_server: str):
    """Add: submitting the form creates a row in the history table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.select_option("#calcType", "addition")
    page.fill("#calcInputs", "4, 6")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    assert page.inner_text("#successMessage").strip() != ""

    # Row for addition should appear (tbody has no header row, so wait for any tr)
    page.wait_for_selector("#calculationsTable tr", timeout=5000)
    table_text = page.inner_text("#calculationsTable")
    assert "addition" in table_text.lower()
    assert "10" in table_text  # 4 + 6 = 10


@pytest.mark.e2e
def test_browse_shows_user_calculations(page: Page, fastapi_server: str):
    """Browse: calculations created via API appear in the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    # Create two calculations via the API
    _create_calculation_via_api(base, token, "multiplication", [3, 7])
    _create_calculation_via_api(base, token, "subtraction", [20, 5])

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable")
    assert "multiplication" in table_text.lower()
    assert "subtraction" in table_text.lower()
    assert "21" in table_text   # 3 * 7 = 21
    assert "15" in table_text   # 20 - 5 = 15


@pytest.mark.e2e
def test_read_view_modal_shows_details(page: Page, fastapi_server: str):
    """Read: clicking View navigates to a detail page with accurate calculation details."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    calc = _create_calculation_via_api(base, token, "division", [100, 4])

    _goto_dashboard(page, base, token, user["username"])

    # Click the first View link
    page.wait_for_selector("a[href*='/dashboard/view/']", timeout=5000)
    page.locator("a[href*='/dashboard/view/']").first.click()

    page.wait_for_url("**/dashboard/view/**", timeout=5000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)

    details_text = page.inner_text("#calcDetails")
    assert "division" in details_text.lower()
    assert "25" in details_text   # 100 / 4 = 25
    assert calc["id"] in details_text


@pytest.mark.e2e
def test_read_view_modal_closes(page: Page, fastapi_server: str):
    """Read: the View page has working back-to-dashboard navigation."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/view/']", timeout=5000)
    page.locator("a[href*='/dashboard/view/']").first.click()

    page.wait_for_url("**/dashboard/view/**", timeout=5000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)

    # Navigate back to dashboard using the back link
    page.locator("a[href='/dashboard']").first.click()
    page.wait_for_url("**/dashboard", timeout=5000)
    page.wait_for_selector("#calculationsTable", timeout=5000)


@pytest.mark.e2e
def test_edit_calculation_updates_result(page: Page, fastapi_server: str):
    """Edit: changing inputs via the edit page recalculates and persists the result."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "multiplication", [2, 3])  # result = 6

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/edit/']", timeout=5000)
    page.locator("a[href*='/dashboard/edit/']").first.click()

    page.wait_for_url("**/dashboard/edit/**", timeout=5000)
    page.wait_for_selector("#editCard:not(.hidden)", timeout=5000)

    # Change inputs to 5, 8  → result should become 40
    page.fill("#calcInputs", "5, 8")
    page.click("#editCalculationForm button[type='submit']")

    # Edit page auto-redirects to view page after saving; verify the updated result there
    page.wait_for_url("**/dashboard/view/**", timeout=8000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)
    assert "40" in page.inner_text("#calcDetails")   # 5 * 8 = 40


@pytest.mark.e2e
def test_edit_modal_cancel_closes_without_changes(page: Page, fastapi_server: str):
    """Edit: clicking Cancel returns to the dashboard leaving the calculation unchanged."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [10, 20])

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/edit/']", timeout=5000)
    page.locator("a[href*='/dashboard/edit/']").first.click()

    page.wait_for_url("**/dashboard/edit/**", timeout=5000)
    page.wait_for_selector("#editCard:not(.hidden)", timeout=5000)

    page.fill("#calcInputs", "99, 99")
    # Cancel navigates back to /dashboard without submitting
    page.get_by_role("link", name="Cancel").click()

    page.wait_for_url("**/dashboard", timeout=5000)
    # Wait for the table to load the (unchanged) calculation
    page.wait_for_function(
        "document.querySelector('#calculationsTable').innerText.includes('30')",
        timeout=8000,
    )
    table_text = page.inner_text("#calculationsTable")
    assert "30" in table_text   # 10 + 20 = 30 (unchanged)


@pytest.mark.e2e
def test_delete_calculation_removes_row(page: Page, fastapi_server: str):
    """Delete: confirming deletion removes the row from the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "subtraction", [50, 20])  # result = 30

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector(".delete-calc", timeout=5000)

    # Accept the confirmation dialog automatically
    page.on("dialog", lambda dialog: dialog.accept())
    page.locator(".delete-calc").first.click()

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    assert "deleted" in page.inner_text("#successMessage").lower()

    # Table should revert to empty state
    page.wait_for_function(
        "document.querySelector('#calculationsTable').innerText.toLowerCase().includes('no calculations')",
        timeout=5000,
    )


@pytest.mark.e2e
def test_all_four_operation_types_display(page: Page, fastapi_server: str):
    """Browse: all four operation types render correctly in the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _create_calculation_via_api(base, token, "subtraction", [10, 3])
    _create_calculation_via_api(base, token, "multiplication", [4, 5])
    _create_calculation_via_api(base, token, "division", [20, 4])

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable").lower()
    for op in ("addition", "subtraction", "multiplication", "division"):
        assert op in table_text, f"Operation '{op}' not found in table"


# ===========================================================================
# NEGATIVE SCENARIOS
# ===========================================================================


@pytest.mark.e2e
def test_add_no_inputs_shows_error(page: Page, fastapi_server: str):
    """Negative/Add: submitting with an empty input field shows an error."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.fill("#calcInputs", "")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    assert page.inner_text("#errorMessage").strip() != ""


@pytest.mark.e2e
def test_add_non_numeric_inputs_shows_error(page: Page, fastapi_server: str):
    """Negative/Add: non-numeric input values trigger client-side validation error."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.fill("#calcInputs", "abc, xyz")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage").lower()
    assert "valid" in error_text or "number" in error_text


@pytest.mark.e2e
def test_add_only_one_number_shows_error(page: Page, fastapi_server: str):
    """Negative/Add: providing only one number shows a validation error."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.fill("#calcInputs", "42")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage").lower()
    assert "two" in error_text or "least" in error_text


@pytest.mark.e2e
def test_add_division_by_zero_shows_error(page: Page, fastapi_server: str):
    """Negative/Add: division with zero divisor is caught client-side."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.select_option("#calcType", "division")
    page.fill("#calcInputs", "10, 0")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage").lower()
    assert "zero" in error_text


@pytest.mark.e2e
def test_edit_non_numeric_inputs_shows_modal_error(page: Page, fastapi_server: str):
    """Negative/Edit: non-numeric values in the edit form show an inline error."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/edit/']", timeout=5000)
    page.locator("a[href*='/dashboard/edit/']").first.click()

    page.wait_for_url("**/dashboard/edit/**", timeout=5000)
    page.wait_for_selector("#editCard:not(.hidden)", timeout=5000)

    page.fill("#calcInputs", "foo, bar")
    page.click("#editCalculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage").lower()
    assert "valid" in error_text or "number" in error_text


@pytest.mark.e2e
def test_edit_single_number_shows_modal_error(page: Page, fastapi_server: str):
    """Negative/Edit: providing only one number in the edit form shows an error."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/edit/']", timeout=5000)
    page.locator("a[href*='/dashboard/edit/']").first.click()

    page.wait_for_url("**/dashboard/edit/**", timeout=5000)
    page.wait_for_selector("#editCard:not(.hidden)", timeout=5000)

    page.fill("#calcInputs", "99")
    page.click("#editCalculationForm button[type='submit']")

    page.wait_for_selector("#errorAlert:not(.hidden)", timeout=5000)
    error_text = page.inner_text("#errorMessage").lower()
    assert "two" in error_text or "least" in error_text


@pytest.mark.e2e
def test_dashboard_redirects_unauthenticated_user(page: Page, fastapi_server: str):
    """Negative/Auth: navigating to /dashboard without a token redirects to /login."""
    base = _base(fastapi_server)

    # Clear any stored tokens
    page.goto(f"{base}/login")
    page.evaluate("() => localStorage.clear()")

    page.goto(f"{base}/dashboard")

    # Should land on /login (the JS redirect is immediate)
    page.wait_for_url(f"{base}/login", timeout=5000)
    assert "/login" in page.url


@pytest.mark.e2e
def test_view_button_shows_correct_calculation(page: Page, fastapi_server: str):
    """Read: View page shows data that matches the calculation returned by the API."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    calc = _create_calculation_via_api(base, token, "addition", [7, 8])  # result = 15

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/view/']", timeout=5000)
    page.locator("a[href*='/dashboard/view/']").first.click()

    page.wait_for_url("**/dashboard/view/**", timeout=5000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)

    details_text = page.inner_text("#calcDetails")
    assert "15" in details_text
    assert calc["id"] in details_text


@pytest.mark.e2e
def test_delete_cancel_keeps_calculation(page: Page, fastapi_server: str):
    """Negative/Delete: cancelling the confirmation dialog keeps the calculation."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "multiplication", [6, 7])  # result = 42

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector(".delete-calc", timeout=5000)

    # Dismiss the confirmation dialog
    page.on("dialog", lambda dialog: dialog.dismiss())
    page.locator(".delete-calc").first.click()

    # Row should still be present
    table_text = page.inner_text("#calculationsTable")
    assert "multiplication" in table_text.lower()
    assert "42" in table_text


@pytest.mark.e2e
def test_user_only_sees_own_calculations(page: Page, fastapi_server: str):
    """Browse: a user cannot see another user's calculations."""
    base = _base(fastapi_server)

    user_a = _unique_user()
    user_b = _unique_user()
    token_a = _register_and_get_token(base, user_a)
    token_b = _register_and_get_token(base, user_b)

    # Create a calculation for user A
    _create_calculation_via_api(base, token_a, "addition", [111, 222])  # result = 333

    # Log in as user B and check the dashboard
    _goto_dashboard(page, base, token_b, user_b["username"])

    table_text = page.inner_text("#calculationsTable")
    # User B should NOT see user A's result
    assert "333" not in table_text


# ===========================================================================
# EXPONENTIATION TESTS
# ===========================================================================


@pytest.mark.e2e
def test_add_exponentiation_via_form(page: Page, fastapi_server: str):
    """Add/Exponentiation: submitting 2^10 via the form shows result 1024."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.select_option("#calcType", "exponentiation")
    page.fill("#calcInputs", "2, 10")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    assert "1024" in page.inner_text("#successMessage")

    page.wait_for_selector("#calculationsTable tr", timeout=5000)
    table_text = page.inner_text("#calculationsTable")
    assert "exponentiation" in table_text.lower()
    assert "1024" in table_text


@pytest.mark.e2e
def test_exponentiation_appears_in_browse_table(page: Page, fastapi_server: str):
    """Browse: exponentiation calculations created via API appear with the correct result."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "exponentiation", [3, 4])  # 3^4 = 81

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable")
    assert "exponentiation" in table_text.lower()
    assert "81" in table_text


@pytest.mark.e2e
def test_all_five_operation_types_display(page: Page, fastapi_server: str):
    """Browse: all five operation types (including exponentiation) render in the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _create_calculation_via_api(base, token, "subtraction", [10, 3])
    _create_calculation_via_api(base, token, "multiplication", [4, 5])
    _create_calculation_via_api(base, token, "division", [20, 4])
    _create_calculation_via_api(base, token, "exponentiation", [2, 8])  # 256

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable").lower()
    for op in ("addition", "subtraction", "multiplication", "division", "exponentiation"):
        assert op in table_text, f"Operation '{op}' not found in table"


@pytest.mark.e2e
def test_exponentiation_view_page_shows_details(page: Page, fastapi_server: str):
    """Read: the View page for an exponentiation calculation shows accurate details."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    calc = _create_calculation_via_api(base, token, "exponentiation", [5, 3])  # 5^3 = 125

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/view/']", timeout=5000)
    page.locator("a[href*='/dashboard/view/']").first.click()

    page.wait_for_url("**/dashboard/view/**", timeout=5000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)

    details_text = page.inner_text("#calcDetails")
    assert "exponentiation" in details_text.lower()
    assert "125" in details_text
    assert calc["id"] in details_text


@pytest.mark.e2e
def test_exponentiation_edit_recalculates(page: Page, fastapi_server: str):
    """Edit: changing inputs on an exponentiation updates the result correctly."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "exponentiation", [2, 3])  # 8

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/edit/']", timeout=5000)
    page.locator("a[href*='/dashboard/edit/']").first.click()

    page.wait_for_url("**/dashboard/edit/**", timeout=5000)
    page.wait_for_selector("#editCard:not(.hidden)", timeout=5000)

    # Change to 2^8 = 256
    page.fill("#calcInputs", "2, 8")
    page.click("#editCalculationForm button[type='submit']")

    page.wait_for_url("**/dashboard/view/**", timeout=8000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)
    assert "256" in page.inner_text("#calcDetails")


# ===========================================================================
# MODULUS TESTS
# ===========================================================================


@pytest.mark.e2e
def test_add_modulus_via_form(page: Page, fastapi_server: str):
    """Add/Modulus: submitting 10 % 3 via the form shows result 1."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _goto_dashboard(page, base, token, user["username"])

    page.select_option("#calcType", "modulus")
    page.fill("#calcInputs", "10, 3")
    page.click("#calculationForm button[type='submit']")

    page.wait_for_selector("#successAlert:not(.hidden)", timeout=5000)
    assert "1" in page.inner_text("#successMessage")

    page.wait_for_selector("#calculationsTable tr", timeout=5000)
    table_text = page.inner_text("#calculationsTable")
    assert "modulus" in table_text.lower()


@pytest.mark.e2e
def test_modulus_appears_in_browse_table(page: Page, fastapi_server: str):
    """Browse: modulus calculations created via API appear with the correct result."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "modulus", [17, 5])  # 17 % 5 = 2

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable")
    assert "modulus" in table_text.lower()
    assert "2" in table_text


@pytest.mark.e2e
def test_all_six_operation_types_display(page: Page, fastapi_server: str):
    """Browse: all six operation types (including modulus) render in the table."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    _create_calculation_via_api(base, token, "addition", [1, 2])
    _create_calculation_via_api(base, token, "subtraction", [10, 3])
    _create_calculation_via_api(base, token, "multiplication", [4, 5])
    _create_calculation_via_api(base, token, "division", [20, 4])
    _create_calculation_via_api(base, token, "exponentiation", [2, 8])
    _create_calculation_via_api(base, token, "modulus", [13, 5])  # 3

    _goto_dashboard(page, base, token, user["username"])

    table_text = page.inner_text("#calculationsTable").lower()
    for op in ("addition", "subtraction", "multiplication", "division", "exponentiation", "modulus"):
        assert op in table_text, f"Operation '{op}' not found in table"


@pytest.mark.e2e
def test_modulus_view_page_shows_details(page: Page, fastapi_server: str):
    """Read: the View page for a modulus calculation shows accurate details."""
    base = _base(fastapi_server)
    user = _unique_user()
    token = _register_and_get_token(base, user)

    calc = _create_calculation_via_api(base, token, "modulus", [10, 3])  # 10 % 3 = 1

    _goto_dashboard(page, base, token, user["username"])

    page.wait_for_selector("a[href*='/dashboard/view/']", timeout=5000)
    page.locator("a[href*='/dashboard/view/']").first.click()

    page.wait_for_url("**/dashboard/view/**", timeout=5000)
    page.wait_for_selector("#calculationCard:not(.hidden)", timeout=5000)

    details_text = page.inner_text("#calcDetails")
    assert "modulus" in details_text.lower()
    assert calc["id"] in details_text
