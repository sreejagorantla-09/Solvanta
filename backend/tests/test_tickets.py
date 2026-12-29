import asyncio
from uuid import uuid4

import httpx
import pytest

from app.main import app
from app.repositories.tickets import Tickets
from app.schemas.profile import Profile
from app.services.auth import current_profile

path = "/api/v1/tickets"
ticket = str(uuid4())
form = dict(subject="Crash", description="Stopped after update", product="Demo")


def send(method, suffix="", data=None, signed=True):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            headers = {"Authorization": "Bearer mock"} if signed else {}
            return await c.request(method, path + suffix, headers=headers, json=data)
    return asyncio.run(run())


def test_no_token():
    response = send("GET", signed=False)
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_validation_does_not_echo_submitted_data(customer):
    marker = "private-example@example.invalid"
    response = send("POST", data={**form, "customer_id": marker})
    assert response.status_code == 422
    assert marker not in response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.fixture
def customer(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, current_profile,
                        lambda: Profile(id=uuid4(), role="customer", full_name=None))


@pytest.mark.parametrize("invalid", [{"customer_id":ticket}, {"priority":"low"}, {"subject":"  "},
                                    {"product":""}, {"description":"a"*20001}])
def test_reject_invalid(customer, invalid):
    assert send("POST", data={**form, **invalid}).status_code == 422


def test_create(customer, monkeypatch):
    async def command(self, op, target, data):
        assert op == "create" and target is None and data["product"] == "Demo"
        return {"id": ticket}
    monkeypatch.setattr(Tickets, "command", command)
    response = send("POST", data=form)
    assert response.status_code == 201 and response.json()["id"] == ticket


def test_customer_permissions(customer):
    assert send("PATCH", f"/{ticket}/assignment").status_code == 403
    assert send("GET", "/queue").status_code == 403
    assert send("GET", "?limit=200").status_code == 422


def test_agent_transition(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, current_profile,
                        lambda: Profile(id=uuid4(), role="agent", full_name=None))
    async def one(self, target):
        return {"status":"open"}
    monkeypatch.setattr(Tickets, "one", one)
    assert send("PATCH", f"/{ticket}/status", {"status":"closed"}).status_code == 409
    assert send("POST", data=form).status_code == 403
