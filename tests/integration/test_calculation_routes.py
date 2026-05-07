import uuid
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient


def _unique_user() -> dict:
    uid = uuid.uuid4().hex[:10]
    return {
        "first_name": "Calc",
        "last_name": "Tester",
        "email": f"calc_{uid}@example.com",
        "username": f"calc_{uid}",
        "password": "SecurePass123!",
        "confirm_password": "SecurePass123!",
    }


def _register_and_get_token(api_client: TestClient) -> str:
    payload = _unique_user()
    api_client.post("/users/register", json=payload)
    login_resp = api_client.post(
        "/users/login",
        json={"username": payload["username"], "password": payload["password"]},
    )
    assert login_resp.status_code == 200
    return login_resp.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_create_addition(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [10.5, 3, 2]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["type"] == "addition"
    assert data["result"] == 15.5
    assert "id" in data
    assert "user_id" in data


def test_create_subtraction(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "subtraction", "inputs": [10, 3, 2]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 5.0


def test_create_multiplication(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "multiplication", "inputs": [2, 3, 4]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 24.0


def test_create_division(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "division", "inputs": [100, 2, 5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 10.0


def test_create_calculation_invalid_type_returns_422(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "logarithm", "inputs": [10, 3]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_create_calculation_division_by_zero_returns_422(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "division", "inputs": [10, 0]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_create_calculation_too_few_inputs_returns_422(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_create_calculation_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
    )
    assert response.status_code == 401


def test_list_calculations(api_client: TestClient):
    token = _register_and_get_token(api_client)
    # Create two calculations
    api_client.post("/calculations", json={"type": "addition", "inputs": [1, 2]}, headers=_auth_headers(token))
    api_client.post("/calculations", json={"type": "subtraction", "inputs": [5, 3]}, headers=_auth_headers(token))

    response = api_client.get("/calculations", headers=_auth_headers(token))
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 2


def test_list_calculations_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.get("/calculations")
    assert response.status_code == 401


def test_list_calculations_only_own(api_client: TestClient):
    token_a = _register_and_get_token(api_client)
    token_b = _register_and_get_token(api_client)

    api_client.post("/calculations", json={"type": "addition", "inputs": [1, 2]}, headers=_auth_headers(token_a))

    response_b = api_client.get("/calculations", headers=_auth_headers(token_b))
    assert response_b.status_code == 200
    # User B should have no calculations
    assert response_b.json() == []


def test_get_calculation_by_id(api_client: TestClient):
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "multiplication", "inputs": [3, 7]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.get(f"/calculations/{calc_id}", headers=_auth_headers(token))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == calc_id
    assert data["result"] == 21.0


def test_get_calculation_invalid_uuid_returns_400(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.get("/calculations/not-a-uuid", headers=_auth_headers(token))
    assert response.status_code == 400
    assert "Invalid calculation id format" in response.json()["detail"]


def test_get_calculation_not_found_returns_404(api_client: TestClient):
    token = _register_and_get_token(api_client)
    random_id = str(uuid.uuid4())
    response = api_client.get(f"/calculations/{random_id}", headers=_auth_headers(token))
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_calculation_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.get(f"/calculations/{uuid.uuid4()}")
    assert response.status_code == 401


def test_update_calculation_inputs(api_client: TestClient):
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "multiplication", "inputs": [3, 4]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.put(
        f"/calculations/{calc_id}",
        json={"inputs": [5, 6]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["result"] == 30.0
    assert data["inputs"] == [5.0, 6.0]


def test_update_calculation_no_inputs(api_client: TestClient):
    """PUT with no inputs field leaves result unchanged."""
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]
    original_result = create_resp.json()["result"]

    response = api_client.put(
        f"/calculations/{calc_id}",
        json={},
        headers=_auth_headers(token),
    )
    assert response.status_code == 200
    assert response.json()["result"] == original_result


def test_update_calculation_invalid_uuid_returns_400(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.put(
        "/calculations/bad-uuid",
        json={"inputs": [1, 2]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 400


def test_update_calculation_not_found_returns_404(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.put(
        f"/calculations/{uuid.uuid4()}",
        json={"inputs": [1, 2]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 404


def test_update_calculation_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.put(f"/calculations/{uuid.uuid4()}", json={"inputs": [1, 2]})
    assert response.status_code == 401


def test_delete_calculation(api_client: TestClient):
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]

    delete_resp = api_client.delete(f"/calculations/{calc_id}", headers=_auth_headers(token))
    assert delete_resp.status_code == 204

    # Verify deletion
    get_resp = api_client.get(f"/calculations/{calc_id}", headers=_auth_headers(token))
    assert get_resp.status_code == 404


def test_delete_calculation_invalid_uuid_returns_400(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.delete("/calculations/bad-id", headers=_auth_headers(token))
    assert response.status_code == 400


def test_delete_calculation_not_found_returns_404(api_client: TestClient):
    token = _register_and_get_token(api_client)
    response = api_client.delete(f"/calculations/{uuid.uuid4()}", headers=_auth_headers(token))
    assert response.status_code == 404


def test_delete_calculation_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.delete(f"/calculations/{uuid.uuid4()}")
    assert response.status_code == 401


def test_patch_calculation_inputs(api_client: TestClient):
    """PATCH /calculations/{id} also updates inputs and recalculates."""
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.patch(
        f"/calculations/{calc_id}",
        json={"inputs": [10, 20]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["result"] == 30.0
    assert data["inputs"] == [10.0, 20.0]


def test_patch_calculation_unauthenticated_returns_401(api_client: TestClient):
    response = api_client.patch(f"/calculations/{uuid.uuid4()}", json={"inputs": [1, 2]})
    assert response.status_code == 401


def test_get_another_users_calculation_returns_404(api_client: TestClient):
    """A user cannot read a calculation they don't own."""
    token_a = _register_and_get_token(api_client)
    token_b = _register_and_get_token(api_client)

    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token_a),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.get(f"/calculations/{calc_id}", headers=_auth_headers(token_b))
    assert response.status_code == 404


def test_update_another_users_calculation_returns_404(api_client: TestClient):
    """A user cannot update a calculation they don't own."""
    token_a = _register_and_get_token(api_client)
    token_b = _register_and_get_token(api_client)

    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token_a),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.put(
        f"/calculations/{calc_id}",
        json={"inputs": [5, 6]},
        headers=_auth_headers(token_b),
    )
    assert response.status_code == 404


def test_delete_another_users_calculation_returns_404(api_client: TestClient):
    """A user cannot delete a calculation they don't own."""
    token_a = _register_and_get_token(api_client)
    token_b = _register_and_get_token(api_client)

    create_resp = api_client.post(
        "/calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=_auth_headers(token_a),
    )
    calc_id = create_resp.json()["id"]

    response = api_client.delete(f"/calculations/{calc_id}", headers=_auth_headers(token_b))
    assert response.status_code == 404


def test_update_division_inputs_to_zero_returns_400(api_client: TestClient):
    """Updating a division calculation to use a zero divisor returns 400."""
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "division", "inputs": [10, 2]},
        headers=_auth_headers(token),
    )
    calc_id = create_resp.json()["id"]

    # CalculationUpdate schema doesn't know the type, so [10, 0] passes schema
    # but get_result() will raise ValueError → 400
    response = api_client.put(
        f"/calculations/{calc_id}",
        json={"inputs": [10, 0]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 400
    assert "zero" in response.json()["detail"].lower()


def test_create_calculation_value_error_returns_400(api_client: TestClient):
    token = _register_and_get_token(api_client)

    with patch("app.main.Calculation.create") as mock_create:
        mock_calc = Mock()
        mock_calc.get_result.side_effect = ValueError("forced calculation error")
        mock_create.return_value = mock_calc

        response = api_client.post(
            "/calculations",
            json={"type": "addition", "inputs": [1.0, 2.0]},
            headers=_auth_headers(token),
        )

    assert response.status_code == 400
    assert "forced calculation error" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Exponentiation tests
# ---------------------------------------------------------------------------

def test_create_exponentiation(api_client: TestClient):
    """2^10 = 1024."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [2, 10]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["type"] == "exponentiation"
    assert data["result"] == 1024.0
    assert "id" in data
    assert "user_id" in data


def test_create_exponentiation_chained(api_client: TestClient):
    """(3^2)^2 = 81 — left-to-right chaining with three inputs."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [3, 2, 2]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 81.0


def test_create_exponentiation_fractional_exponent(api_client: TestClient):
    """4^0.5 = 2.0 (square root)."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [4, 0.5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == pytest.approx(2.0)


def test_create_exponentiation_zero_exponent(api_client: TestClient):
    """Any base^0 = 1.0."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [99, 0]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 1.0


def test_create_exponentiation_negative_base_fractional_exponent_returns_400(api_client: TestClient):
    """Negative base with fractional exponent is complex — should return 400."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [-2, 0.5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 400


def test_create_exponentiation_too_few_inputs_returns_422(api_client: TestClient):
    """Single input is invalid — schema rejects it."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_update_exponentiation_recalculates(api_client: TestClient):
    """Updating inputs of an exponentiation recalculates the result."""
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "exponentiation", "inputs": [2, 3]},
        headers=_auth_headers(token),
    )
    assert create_resp.json()["result"] == 8.0
    calc_id = create_resp.json()["id"]

    update_resp = api_client.put(
        f"/calculations/{calc_id}",
        json={"inputs": [3, 3]},
        headers=_auth_headers(token),
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["result"] == 27.0


# ---------------------------------------------------------------------------
# Modulus tests
# ---------------------------------------------------------------------------

def test_create_modulus(api_client: TestClient):
    """10 % 3 = 1."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [10, 3]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["type"] == "modulus"
    assert data["result"] == 1.0
    assert "id" in data


def test_create_modulus_chained(api_client: TestClient):
    """(17 % 5) % 3 = 2 % 3 = 2."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [17, 5, 3]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 2.0


def test_create_modulus_exact_division(api_client: TestClient):
    """9 % 3 = 0."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [9, 3]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    assert response.json()["result"] == 0.0


def test_create_modulus_by_zero_returns_400(api_client: TestClient):
    """Modulus by zero returns 400."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [10, 0]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 400
    assert "zero" in response.json()["detail"].lower()


def test_create_modulus_too_few_inputs_returns_422(api_client: TestClient):
    """Single input is rejected by the schema."""
    token = _register_and_get_token(api_client)
    response = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [5]},
        headers=_auth_headers(token),
    )
    assert response.status_code == 422


def test_update_modulus_recalculates(api_client: TestClient):
    """Updating modulus inputs recalculates correctly."""
    token = _register_and_get_token(api_client)
    create_resp = api_client.post(
        "/calculations",
        json={"type": "modulus", "inputs": [10, 3]},
        headers=_auth_headers(token),
    )
    assert create_resp.json()["result"] == 1.0
    calc_id = create_resp.json()["id"]

    update_resp = api_client.put(
        f"/calculations/{calc_id}",
        json={"inputs": [20, 7]},
        headers=_auth_headers(token),
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["result"] == pytest.approx(6.0)
