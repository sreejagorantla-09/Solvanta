import asyncio
from uuid import uuid4

import httpx
import pytest

from app.main import app
from app.repositories.tickets import Tickets
from app.schemas.profile import Profile
from app.services.auth import current_profile


@pytest.fixture
def send(monkeypatch):
    def invoke(role, url, method="GET", data=None):
        monkeypatch.setitem(app.dependency_overrides, current_profile,
                            lambda: Profile(id=uuid4(), role=role, full_name=None))
        async def run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                return await c.request(method, "/api/v1/"+url, json=data,
                                       headers={"Authorization": "Bearer test"})
        return asyncio.run(run())
    return invoke


@pytest.mark.parametrize("role", ["customer", "agent"])
def test_admin_only(send, role):
    for page in ("users", "overview", "history"):
        assert send(role, "admin/portal/"+page).status_code == 403
    assert send(role, "admin/portal/users/"+str(uuid4()), "PATCH", {}).status_code == 403


def test_role_change(send, monkeypatch):
    async def mock(self, path, payload):
        assert path == "rpc/portal_admin" and payload["op"] == "change"
        assert payload["previous_role"] == "customer"
        return {"role": payload["desired_role"]}
    monkeypatch.setattr(Tickets, "request", mock)
    url = "admin/portal/users/"+str(uuid4())
    data = dict(previous_role="customer", desired_role="admin", expected="2026-01-01T00:00:00Z")
    assert send("admin", url, "PATCH", data).status_code == 422
    data["desired_role"] = "agent"
    response = send("admin", url, "PATCH", data)
    assert response.json() == {"role":"agent"}
    assert "no-store" in response.headers["cache-control"]


@pytest.mark.parametrize("term,key,value", [
    ("SOL-1003", "reference", "eq.1003"),
    ("crash", "subject", "ilike.*crash*"),
])
def test_customer_search(send, monkeypatch, term, key, value):
    async def mock(self, path, params):
        assert path == "tickets"
        assert params[key] == value
        assert params["archived_at"] == "is.null"
        return []
    monkeypatch.setattr(Tickets, "request", mock)
    assert send("customer", "tickets?search="+term).status_code == 200
