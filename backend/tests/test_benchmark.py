import asyncio
from uuid import uuid4

import httpx
import pytest

from app.api.evaluation import local_report
from app.main import app
from app.schemas.profile import Profile
from app.services.auth import current_profile
from scripts.benchmark_inputs import DATA, dataset, fingerprint
from scripts.score_benchmark import retrieval, quality, sweep
import json


def test_precision_and_no_match():
    rows = [dict(relevant=["A","B"],top={"x":["C","B"]},ms={"x":1}),
            dict(relevant=[],top={"x":[]},ms={"x":4})]
    r = retrieval(rows,"x")
    assert r["5"] == dict(precision=.2,recall=.5,mrr=.5)
    assert r["1"]["recall"] == 0 and r["empty_correct"] == 1
    assert r["p95_ms"] == 4


def test_fixture_isolation():
    data = dataset()
    normalized = {q["text"].strip().lower() for q in data}
    assert len(normalized) == len(data) == 120
    corpus = json.loads((DATA/"synthetic/historical_tickets.json").read_text(encoding="utf8"))
    sources = {r["source_ticket_id"] for r in corpus if r["is_verified"]}
    assert all(set(q["relevant"]) <= sources for q in data)
    assert not normalized.intersection(m["body"].strip().lower() for r in corpus for m in r["messages"])
    assert not normalized.intersection(q["text"].strip().lower() for q in json.loads(
        (DATA/"evaluation/retrieval/cases.json").read_text(encoding="utf8")))


def test_report_integrity():
    r=local_report()
    assert r["fingerprint"]==fingerprint()
    assert not set(x["id"] for x in r["calibration"]) & {x["id"] for x in r["cases"]}
    assert r["quality"]==quality(r["cases"])
    assert r["thresholds"]==sweep(r["calibration"])
    for method,metrics in r["retrieval"].items():
        assert metrics==retrieval(r["cases"],method)


@pytest.mark.parametrize("role",["agent","customer","admin"])
def test_access(monkeypatch,role):
    monkeypatch.setitem(app.dependency_overrides,current_profile,
                        lambda: Profile(id=uuid4(),role=role,full_name=None))
    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            path="/api/v1/admin/reports/"
            response=await c.get(path+"local")
            if role=="admin":
                assert response.status_code==200
                assert "no-store" in response.headers["cache-control"]
            else:
                assert response.status_code==403
                assert (await c.post(path+"import")).status_code==403
                assert (await c.get(path+"analytics")).status_code==403
    asyncio.run(check())
