import asyncio

import httpx
import pytest

from app.main import app
from app.services import auth

uid = "00000000-0000-4000-8000-000000000001"


def call(path="/auth/me", token="synthetic"):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            return await client.get("/api/v1" + path, headers=headers)
    return asyncio.run(run())


def test_missing():
    assert call(token=None).status_code == 401


@pytest.mark.parametrize("role,path,status", [
    ("invalid", "/auth/me", 401),
    ("missing", "/auth/me", 403),
    ("outage", "/auth/me", 503),
    ("bad_identity", "/admin/access", 503),
    ("bad_profiles", "/admin/access", 503),
    ("wrong_owner", "/admin/access", 403),
    ("customer", "/auth/me", 200),
    ("customer", "/admin/access", 403),
    ("agent", "/admin/access", 403),
    ("admin", "/admin/access", 200),
])
def test_access(monkeypatch, role, path, status):
    def handle(request):
        assert request.headers["Authorization"] == "Bearer synthetic"
        if request.url.path == "/auth/v1/user":
            if role == "invalid":
                return httpx.Response(401)
            if role == "outage":
                return httpx.Response(500)
            if role == "bad_identity":
                return httpx.Response(200, json={"id": 42})
            return httpx.Response(200, json={"id": uid, "user_metadata": {"role": "admin"}})
        assert request.url.params["id"] == "eq." + uid
        if role == "bad_profiles":
            return httpx.Response(200, json={"role": "admin"})
        if role == "wrong_owner":
            return httpx.Response(200, json=[{"id": uid[:-1]+"2", "role": "admin", "full_name": None}])
        rows = [] if role == "missing" else [{"id": uid, "role": role, "full_name": None}]
        return httpx.Response(200, json=rows)

    original = auth.auth_client
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")

    def factory(token):
        client = original(token)
        return httpx.AsyncClient(base_url=client.base_url, headers=client.headers,
                                 transport=httpx.MockTransport(handle))

    monkeypatch.setattr(auth, "auth_client", factory)
    result = call(path)
    assert result.status_code == status
    if path == "/auth/me" and status == 200:
        assert result.json()["role"] == role
