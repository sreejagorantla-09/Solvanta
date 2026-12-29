import asyncio

import httpx
import pytest

from app.core.config import frontend_origin

from app.main import app


path = "/api/v1/health"


@pytest.mark.parametrize("origin", ["*", "http://example.org", "https://example.org/path",
                                    "https://user@example.org", "https://example.org:65536"])
def test_invalid_deployment_origin(origin):
    with pytest.raises(ValueError):
        frontend_origin(origin)


def test_https_deployment_origin():
    assert frontend_origin("https://desk.example.org") == "https://desk.example.org"


def request(method, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_health():
    response = request("GET")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "Solvanta API is running successfully.",
    }


def test_frontend_can_read_response():
    origin = "http://localhost:5173"
    response = request("GET", headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin


def test_other_origin_gets_no_browser_permission():
    response = request("GET", headers={"Origin": "https://example.org"})
    assert "access-control-allow-origin" not in response.headers


def test_health_is_read_only():
    assert request("POST").status_code == 405


def test_throttling_and_recovery(monkeypatch):
    from app import main
    from app.core import limits

    window = limits.RequestWindow(limit=1, capacity=2)
    monkeypatch.setattr(main, "requests", window)
    monkeypatch.setattr(limits, "monotonic", lambda: 10)
    assert request("GET").status_code == 200
    response = request("GET", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert window.retry_after("another") == 0
    monkeypatch.setattr(limits, "monotonic", lambda: 70)
    assert request("GET").status_code == 200
    assert window.retry_after("third") == 0
    assert len(window.clients) == 2
