"""Tests for login and permission checks through the API."""

import pytest
from conftest import LoginHeaders
from fastapi.testclient import TestClient

from supply_risk.access.models import Label, Role
from supply_risk.access.policy import can_read

ENDPOINTS = {
    "/operations/stock": Label.GENERAL,
    "/operations/prices": Label.PRICING,
    "/operations/customer-orders": Label.CUSTOMER,
}


@pytest.mark.parametrize("path", ["/auth/me", *ENDPOINTS])
def test_login_is_required(client: TestClient, path: str) -> None:
    """Requests without a valid token are refused."""
    assert client.get(path).status_code == 401
    forged = {"Authorization": "Bearer not-a-token"}
    assert client.get(path, headers=forged).status_code == 401


@pytest.mark.parametrize("email", ["sales_manager@orvane.example", "x@y.example"])
def test_failed_logins_look_the_same(client: TestClient, email: str) -> None:
    """The reply does not reveal whether an email exists."""
    form = {"username": email, "password": "wrong"}
    response = client.post("/auth/login", data=form)
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}


def test_profile_shows_identity(client: TestClient, login: LoginHeaders) -> None:
    """A user can see their own tenant, role and labels."""
    headers = login("orvane", Role.PROCUREMENT_MANAGER)
    assert client.get("/auth/me", headers=headers).json() == {
        "email": "procurement_manager@orvane.example",
        "tenant_id": "orvane",
        "role": "procurement_manager",
        "labels": ["general", "pricing"],
    }


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("path", list(ENDPOINTS))
def test_endpoints_follow_role(
    client: TestClient, login: LoginHeaders, role: Role, path: str
) -> None:
    """Roles without access get a clear refusal, not an empty list."""
    response = client.get(path, headers=login("orvane", role))
    if can_read(role, ENDPOINTS[path]):
        assert response.status_code == 200
        assert response.json()
    else:
        assert response.status_code == 403


def test_same_order_id_stays_separate(client: TestClient, login: LoginHeaders) -> None:
    """Both tenants have order CO-1001, and each sees only its own."""
    names = {}
    for tenant_id in ("orvane", "tessmark"):
        headers = login(tenant_id, Role.SALES_MANAGER)
        orders = client.get("/operations/customer-orders", headers=headers).json()
        names[tenant_id] = {order["customer_name"] for order in orders}
    assert "Fernhill University" in names["orvane"]
    assert "Pinegate Homes" in names["tessmark"]
    assert names["orvane"].isdisjoint(names["tessmark"])
