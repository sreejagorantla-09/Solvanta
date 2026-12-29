import asyncio
import json
from uuid import uuid4

import httpx
import numpy as np
import pytest

from app.api.embeddings import make_batch, repository
from app.main import app
from app.rag.embeddings import provider as p
from app.schemas.profile import Profile
from app.services.auth import current_profile


@pytest.mark.parametrize("bad", [np.zeros((1,384)), np.ones((1,383)),
                                 np.full((1,384), np.nan), np.ones((2,384))])
def test_reject_invalid(bad):
    with pytest.raises(ValueError):
        p.normalize(bad, 1)


def test_real_cpu(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "local")
    if not (p.ROOT/"model.onnx").exists():
        pytest.skip("Install MiniLM for local inference tests")
    related, unrelated = p.preview()["similarity"]
    assert related > unrelated
    short = "startup error " * 260
    vectors = p.embed([short, short+" payment failed "*70])
    assert vectors.shape == (2,384)
    assert not np.allclose(*vectors)
    assert np.allclose(np.linalg.norm(vectors,axis=1),1)
    row = make_batch([dict(knowledge_id="a",source_revision="r",input_hash="h",input_text="Crash")])[0]
    assert len(json.loads(row["embedding"])) == 384
    assert "input_text" not in row


def test_loopback(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER","loopback")
    monkeypatch.setenv("EMBEDDING_MODEL","demo")
    monkeypatch.setenv("EMBEDDING_REVISION","1")
    monkeypatch.setenv("EMBEDDING_URL","https://example.org/v1/embeddings")
    with pytest.raises(ValueError):
        p.configured()
    monkeypatch.setenv("EMBEDDING_URL","http://127.0.0.1:1234/v1/embeddings")
    codes = iter([429,200])
    def post(client,url,json):
        return httpx.Response(next(codes),request=httpx.Request("POST",url),
                              headers={"retry-after":"0"},json={"model":"demo","data":[
                                  {"index":0,"embedding":[1]*384}]})
    monkeypatch.setattr(httpx.Client,"post",post)
    assert p.embed(["fiction"]).shape == (1,384)


def visit(path, method="GET"):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
            return await client.request(method,"/api/v1/admin/embeddings/"+path,
                                        headers={"Authorization":"Bearer mock"})
    return asyncio.run(send())


@pytest.mark.parametrize("role", ["customer","agent"])
def test_roles(monkeypatch,role):
    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role=role,full_name=None))
    for path in ["summary","runs","process","preview"]:
        assert visit(path,"GET" if path in ("summary","runs") else "POST").status_code==403


def test_no_work_and_failure(monkeypatch):
    class FakeStore:
        provider = p.MiniLM
        rows = []
        calls = []
        async def job(self, action, **kwargs):
            self.calls.append(action)
            return self.rows
    store = FakeStore()
    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role="admin",full_name=None))
    monkeypatch.setitem(app.dependency_overrides,repository,lambda:store)
    assert visit("process","POST").json() == {"done":True,"saved":0}
    store.rows = [{"input_text":"fiction"}]
    def unavailable():
        raise RuntimeError("private details")
    monkeypatch.setattr(p,"local",unavailable)
    result = visit("process","POST")
    assert result.status_code==503 and "private details" not in result.text
    assert store.calls==["next","next","failure"]
