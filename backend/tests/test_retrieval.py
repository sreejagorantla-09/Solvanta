import asyncio
from uuid import uuid4

import httpx
import pytest

from app.api.retrieval import repository
from app.main import app
from app.rag.retrieval import pipeline as p
from app.schemas.profile import Profile
from app.services.auth import current_profile


def hit(key,sem=None,kw=None,exact=False,**context):
    return dict(id=key,source_ticket_id=key,semantic=sem,keyword=kw,exact=exact,
                is_verified=True,**context)


def test_fusion():
    a,b,c=hit("A",.8,.2,True),hit("B",.7,.5),hit("C",.5,None,True)
    result=p.rank([c,b,a,a],{},5)
    assert len(result)==3
    assert result[0]["id"]=="A"
    assert result[0]["rrf"]==pytest.approx(2/61+1/62)
    assert result[-1]["ranks"]["exact"]==1


def test_conflicts_and_unknown():
    rows=[hit("A",.9,product="Other"),hit("B",.7,operating_system="iOS 17"),
          hit("C",.6),hit("D",.55,product="TaskFlow",operating_system="Android 14")]
    results=p.rank(rows,dict(product="taskflow",operating_system="Android 14"),5)
    assert [r["id"] for r in results]==["D","C"]
    assert "Unknown product" in results[1]["reasons"]


def test_weak_and_unverified():
    assert not p.rank([hit("A",.1),hit("B",.9)|{"is_verified":False}],{},5)


def test_shared_code_requires_context():
    rows=[hit("sync",.8,None,True,category="Network"),
          hit("export",.8,None,True,category="Other",issue="Unsupported feature"),
          hit("crash",.7,None,True,category="Other",issue="App crashes on launch")]
    assert [r["id"] for r in p.rank(rows,{"category":"Application crash"},5)]==["crash"]


def test_code_and_privacy(monkeypatch):
    def no_embed(*args):
        pytest.fail("Exact search should skip inference")
    monkeypatch.setattr(p,"embed",no_embed)
    args,_=p.prepare(p.Search(text="err_504"))
    assert args["codes"]==["ERR_504"] and not args["query_text"]
    args,_=p.prepare(p.Search(mode="exact",text="err_5040. ERR_5040"))
    assert args["codes"]==["ERR_5040"]
    args,_=p.prepare(p.Search(mode="keyword",text="Contact test@example.com about sync"))
    assert "example.com" not in str(args)
    monkeypatch.setattr(p,"sanitize",lambda text:{"status":"quarantined","text":None})
    with pytest.raises(ValueError):
        p.prepare(p.Search(text="demo"))


def visit(method,path,body=None):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
            return await client.request(method,"/api/v1/retrieval/"+path,json=body,
                                        headers={"Authorization":"Bearer mock"})
    return asyncio.run(send())


@pytest.mark.parametrize("role",["admin","agent","customer"])
def test_routes(monkeypatch,role):
    class Fake:
        async def call(self,action,**params):
            if action=="evidence":
                return [{"text":"Masked example"}]
            assert params["codes"]==["ERR_504"]
            return {"eligible":1,"rows":[hit("A",exact=True)]}

    monkeypatch.setitem(app.dependency_overrides,current_profile,lambda:Profile(id=uuid4(),role=role,full_name=None))
    monkeypatch.setitem(app.dependency_overrides,repository,Fake)
    response=visit("POST","search",dict(text="ERR_504"))
    evidence=visit("GET","evidence/"+str(uuid4()))
    if role=="customer":
        assert response.status_code==evidence.status_code==403
    else:
        assert response.status_code==evidence.status_code==200
        assert response.json()["results"][0]["ranks"]=={"exact":1}
        invalid=visit("POST","search",{"text":"secret-value","limit":100})
        assert invalid.status_code==422 and "secret-value" not in invalid.text
