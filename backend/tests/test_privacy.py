import asyncio
import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from app.main import app
from app.rag.sanitization import pipeline
from app.schemas.profile import Profile
from app.services.auth import current_profile
from app.services.sanitization import batch

base="/api/v1/admin/privacy"
fixtures=Path(__file__).resolve().parents[2]/"data/evaluation/privacy/privacy_test_cases.json"


def visit(suffix, body=None, signed=True):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
            headers={"Authorization":"Bearer mock"} if signed else {}
            return await client.request("GET" if body is None else "POST",base+suffix,headers=headers,content=body)
    return asyncio.run(send())


@pytest.mark.parametrize("role",["customer","agent"])
def test_restricted(monkeypatch,role):
    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role=role,full_name=None))
    for endpoint in ["/summary","/samples","/quarantine","/runs"]:
        assert visit(endpoint).status_code==403
    assert visit("/preview","demo").status_code==403
    assert visit("/runs?scope=live","").status_code==403


def test_worker_and_size(monkeypatch):
    assert visit("/summary",signed=False).status_code==401
    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role="admin",full_name=None))
    monkeypatch.delenv("SOLVANTA_PRIVACY_WORKER",raising=False)
    assert visit("/summary").status_code==503
    assert visit("/preview","x"*16001).status_code==413
    assert visit("/preview",b"\xff").status_code==422


def test_failure_never_returns_input(monkeypatch,caplog):
    def unavailable():
        raise RuntimeError("PRIVATE_INPUT")
    monkeypatch.setattr(pipeline,"engines",unavailable)
    result=batch([dict(kind="live",source_id=str(uuid4()),body="PRIVATE_INPUT")])[0]
    assert result["status"]=="failed" and result["text"] is None
    assert "PRIVATE_INPUT" not in str(result)+caplog.text
    with pytest.raises(ValueError):
        pipeline.for_ai(result)


def test_no_stale_output():
    with pytest.raises(ValueError):
        pipeline.for_ai(dict(text="hello",status="passed",policy_version="old"))


@pytest.mark.parametrize("case",json.loads(fixtures.read_text(encoding="utf8")) +
                         json.loads(fixtures.with_name("challenge.json").read_text(encoding="utf8")))
def test_regressions(case):
    result=pipeline.sanitize(case["text"])
    assert result["status"]!="failed"
    if result["status"]=="passed":
        assert not any(value in result["text"] for value in case["sensitive"])
    else:
        assert result["text"] is None
    for value in case["keep"]:
        assert value in (result["text"] or "")


def test_preview(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role="admin",full_name=None))
    result=visit("/preview","Email mira@example.com about ERR_504")
    assert result.status_code==200 and result.headers["cache-control"]=="no-store"
    assert "[EMAIL]" in result.json()["text"] and "mira@" not in result.text


def test_block_and_merge():
    result=pipeline.sanitize("-----BEGIN PRIVATE KEY-----")
    assert result["status"]=="quarantined" and result["text"] is None
    assert pipeline.sanitize("password=demo@example.com")["text"]=="password=[PASSWORD]"
    assert pipeline.sanitize("x"*20001)["text"] is None
