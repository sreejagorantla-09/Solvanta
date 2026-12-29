import asyncio
import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from collections import Counter

from app.main import app
from app.services.auth import current_profile
from app.schemas.profile import Profile
from app.rag.ingestion.pipeline import prepare
from app.repositories.ingestion import Imports
from scripts.generate_synthetic_data import generate

base = "/api/v1/admin/ingestion"
folder = Path(__file__).resolve().parents[2]/"data"/"synthetic"
raw = (folder/"historical_tickets.json").read_bytes()


def post(body, media="application/json", route="validate", signed=True):
    async def send():
        headers = {"Content-Type":media}
        if signed:
            headers["Authorization"] = "Bearer test"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            return await c.post(base+"/"+route, content=body, headers=headers)
    return asyncio.run(send())


def login(monkeypatch, role):
    monkeypatch.setitem(app.dependency_overrides, current_profile,
                        lambda: Profile(id=uuid4(), role=role, full_name=None))


def test_distribution():
    expected = generate()
    assert expected == json.loads(raw) == generate()
    assert Counter(t["subtype"] or t["category"] for t in expected) == {
        "Authentication":35, "Application crash":35, "Network":30, "Payment":25,
        "Notifications":20, "Performance":20, "Compatibility":15, "Security":10, "General inquiry":10,
    }
    assert len({t["product"] for t in expected if "ERR_504" in t["error_codes"]}) >= 3
    assert any("example.com" in m["body"] for t in expected for m in t["messages"])
    report, tickets = prepare(raw, "json")
    assert (report.valid, report.messages, report.verified) == (200,1410,160)
    assert sum(t["status"]=="reopened" for t in tickets)==10
    assert sum(t["status"]=="unresolved" for t in tickets)==20
    assert prepare((folder/"historical_tickets.csv").read_bytes(),"csv") == (report,tickets)


def test_order_and_errors():
    first = generate()[0]
    first["messages"].reverse()
    report, items = prepare(json.dumps([first]).encode(),"json")
    assert items[0]["messages"][0]["sequence_no"]==1
    assert prepare(json.dumps([first, first]).encode(),"json")[0].rejected==2
    first["messages"][0]["sequence_no"]=1
    assert prepare(json.dumps([first]).encode(),"json")[0].rejected==1
    assert prepare((folder/"invalid_tickets.json").read_bytes(),"json")[0].rejected==3


def test_bad_evidence():
    ticket = next(t for t in generate() if t["is_verified"])
    for change in [{"status":"reopened"},{"verification_sequence":3},{"messages":ticket["messages"][:-1]}]:
        assert prepare(json.dumps([{**ticket,**change}]).encode(),"json")[0].rejected==1


@pytest.mark.parametrize("role", ["customer","agent"])
def test_not_admin(role,monkeypatch):
    login(monkeypatch,role)
    for route in ["validate","import"]:
        assert post(raw,route=route).status_code==403


def test_unauthenticated():
    assert post(raw,signed=False).status_code==401


def test_validate(monkeypatch):
    login(monkeypatch,"admin")
    assert post(raw).json()["valid"]==200
    assert post((folder/"historical_tickets.csv").read_bytes(),"text/csv").json()["valid"]==200
    assert post(b"[]","image/png").status_code==415
    assert post(b"{"*10).status_code==422
    assert post(b"a"*2097153).status_code==413
    assert post(json.dumps([{}]*501).encode()).status_code==422
    assert post(b"a,b\n1,2","text/csv").status_code==422
    response = post(b'[{"private@example.com":"secret"}]')
    assert response.json()["rejected"]==1 and "private@example.com" not in response.text


def test_import(monkeypatch):
    login(monkeypatch,"admin")
    async def save(self,fmt,records,preview):
        assert fmt=="json" and len(records)==preview.valid==200
        return dict(id=str(uuid4()),format=fmt,total=200,inserted=200,updated=0,skipped=0,
                    rejected=0,created_at="2026-12-27T00:00:00Z")
    monkeypatch.setattr(Imports,"save",save)
    assert post(raw,route="import").status_code==201
