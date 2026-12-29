import asyncio
from uuid import uuid4

import httpx
import pytest

from app.main import app
from app.schemas.profile import Profile
from app.services.auth import current_profile
from app.services.knowledge import extract


def fixture(*texts):
    return dict(id="test", revision="r", priority="high", source_status="resolved",
                source_verified=True, verification_sequence=len(texts),
                details='Crash\nTaskFlow\n2.4\nAndroid 14\nApplication crash\n\n["ERR_504"]',
                messages=[dict(id=str(i), sequence_no=i, speaker="customer" if i % 2 else "agent",
                               text=s) for i,s in enumerate(texts,1)])


def test_order_and_evidence():
    row = fixture("App crashes", "Please reset the cache.", "Still crashing.",
                  "Our checks suggest version 2.4 has a regression. Please install 2.4.1.",
                  "Confirmed: the issue is resolved. I followed your advice to install 2.4.1.")
    row["messages"].reverse()
    result = extract(row)
    assert result["is_verified"] and result["root_cause"] is None
    assert result["hypothesis"] == "version 2.4 has a regression"
    assert result["error_codes"] == ["ERR_504"]
    assert result["failed_attempts"] == ["reset the cache."]
    assert result["resolution"] == "install 2.4.1."
    assert result["provenance"]["resolution"] == ["4"]
    assert result["provenance"]["outcome"] == ["5"]
    row["messages"].pop(1)
    with pytest.raises(ValueError):
        extract(row)


@pytest.mark.parametrize("reply", ["That worked. But it returned.", "Thanks", "Still blocked.",
                                   "Not resolved.", "Fixed?", "It worked this morning."])
def test_uncertain(reply):
    result = extract(fixture("Crash", "Please restart.", reply))
    assert not result["is_verified"] and result["resolution"] is None


@pytest.mark.parametrize("change", [dict(source_verified=False), dict(source_status="reopened"),
                                    dict(source_status="unresolved"), dict(verification_sequence=1)])
def test_source_guards(change):
    assert not extract(fixture("Error", "Please restart.", "That worked.") | change)["is_verified"]


def test_long_thread_and_explicit_cause():
    row = fixture("Crash", *(["More details?", "x"*9000]*48),
                  "Root cause: blocked port. Please contact IT.", "Resolved.")
    result = extract(row)
    assert result["root_cause"] == "blocked port"
    assert result["resolution"] == "contact IT."
    assert result["provenance"]["outcome"] == ["99"]


@pytest.mark.parametrize("role", ["customer","agent","admin"])
def test_api_permissions(monkeypatch, role):
    monkeypatch.setitem(app.dependency_overrides, current_profile,
                        lambda: Profile(id=uuid4(), role=role, full_name=None))
    monkeypatch.delenv("SOLVANTA_PRIVACY_WORKER", raising=False)

    async def visit():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                     headers={"Authorization":"Bearer mock"}) as client:
            for method, path in [("GET","records"), ("POST","process"), ("GET",f"records/{uuid4()}")]:
                res = await client.request(method, "/api/v1/admin/knowledge/"+path)
                assert res.status_code == (503 if role == "admin" else 403)

    asyncio.run(visit())
