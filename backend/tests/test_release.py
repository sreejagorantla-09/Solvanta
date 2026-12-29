"""Check the ASGI application without contacting a hosted project."""
import asyncio
import re

import httpx
import pytest

from app.main import app


def operations():
    for path, methods in app.openapi()["paths"].items():
        if path != "/api/v1/health":
            for method in methods:
                yield method, path


@pytest.mark.parametrize("method,path", list(operations()))
def test_anonymous_access_is_denied(method, path):
    async def run():
        target = re.sub(r"\{[^}]+\}", "00000000-0000-4000-8000-000000000001", path)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.request(method, target)
            assert response.status_code in (401, 403)
            assert response.headers["cache-control"] == "no-store"

    asyncio.run(run())
