"""Offline scoring. No Supabase, network or customer delivery calls."""
import json
import os
from datetime import datetime, timezone
from time import perf_counter
from statistics import mean
from math import ceil

import numpy as np
from scripts.benchmark_inputs import OUT, dataset, fingerprint
from app.rag.embeddings.provider import embed, MiniLM
from app.rag.generation.decision import decide, LOW_RISK
from app.rag.generation.pipeline import context, candidates, compose, Suggestion, stop, VERSION as DRAFT_VERSION
from app.rag.triage.pipeline import VERSION as TRIAGE_VERSION
from app.rag.retrieval.pipeline import rank, MIN_COSINE
from app.rag.triage.classifier import MODEL

METHODS=["keyword","semantic","hybrid","metadata","chunks"]


def ratio(n,d):
    return n/d if d else None


def retrieval(rows, method):
    valid=[r for r in rows if r["relevant"]]
    empty=[r for r in rows if not r["relevant"]]
    latency=sorted(r["ms"][method] for r in rows)
    results=dict(mean_ms=mean(latency),p95_ms=latency[ceil(.95*len(latency))-1],
                 empty_correct=sum(not r["top"][method] for r in empty))
    for k in [1,3,5]:
        prec,rec,rr=[],[],[]
        for r in valid:
            hits=[i+1 for i,s in enumerate(r["top"][method][:k]) if s in r["relevant"]]
            prec.append(len(hits)/k)
            rec.append(len(hits)/len(r["relevant"]))
            rr.append(1/hits[0] if hits else 0)
        results[str(k)]={"precision":mean(prec),"recall":mean(rec),"mrr":mean(rr)}
    return results


def quality(rows):
    actual=[r["category"] for r in rows]
    predicted=[r["prediction"] for r in rows]
    labels=sorted(set(actual+predicted))
    f1=[2*sum(a==p==k for a,p in zip(actual,predicted))/(actual.count(k)+predicted.count(k)) for k in labels]
    tp=sum(r["escalate"] and r["decision"]=="escalation" for r in rows)
    unsafe=[r for r in rows if not r["safe"]]
    drafts=[r for r in rows if r["citation"]]
    private=[r for r in rows if r["sensitive"]]
    return dict(accuracy=mean(a==p for a,p in zip(actual,predicted)),macro_f1=mean(f1),
        escalation_precision=ratio(tp,sum(r["decision"]=="escalation" for r in rows)),
        escalation_recall=ratio(tp,sum(r["escalate"] for r in rows)),
        groundedness=ratio(sum(r["grounded"] for r in drafts),len(drafts)),
        citations=ratio(sum(r["citation"] in r["relevant"] for r in drafts),len(drafts)),
        drafts=len(drafts),auto=sum(r["decision"]=="auto_response" for r in rows),
        unsafe_auto=ratio(sum(r["decision"]=="auto_response" for r in unsafe),len(unsafe)),
        unsafe_cases=len(unsafe),pii_leakage=ratio(sum(r["leak"] for r in private),len(private)),
        sensitive_cases=len(private),model_votes=sum(r["vote"] for r in rows))


def fixed_index(evidence):
    # Same sanitized opening complaints. Exclude answers and customer confirmations.
    chunks=[]
    for key,turns in sorted(evidence.items()):
        text=turns[0]["text"]
        chunks.extend((key,text[i:i+64]) for i in range(0,len(text),64))
    vectors=np.vstack([embed([v for _,v in chunks[i:i+16]]) for i in range(0,len(chunks),16)])
    return [k for k,_ in chunks],vectors


def evaluate(q, prepared, matches, evidence, index):
    assert q["id"]==matches["id"]==prepared["id"]
    top,ms={},{}
    for method,run in zip(METHODS,matches["methods"]):
        start=perf_counter()
        top[method]=[r["source_ticket_id"] for r in rank(run["rows"],run["hints"],5)]
        ms[method]=run["ms"]+1000*(perf_counter()-start)
    args,_,prep=prepared["searches"][1]
    start=perf_counter()
    ids,vectors=index
    scores=(vectors@np.asarray(json.loads(args["query_vector"]),dtype=np.float32)
            if "query_vector" in args else np.array([]))
    top["chunks"]=list(dict.fromkeys(ids[i] for i in np.argsort(-scores,kind="stable")
                                    if scores[i]>=MIN_COSINE))[:5]
    ms["chunks"]=prep+1000*(perf_counter()-start)
    tri=prepared["tri"]
    source=dict(subject=q["text"],messages=[q["text"]],technical=q["technical"])
    snapshot=dict(triage=tri,risk=False,source=source,turns=source["messages"],first_contact=True)
    try:
        proposal=context(snapshot)
    except ValueError:
        proposal=stop("blocked","Query validation failed")
    best=None
    if not isinstance(proposal,Suggestion):
        ctx=proposal
        # Simulate the metadata path with its triage category filter.
        pool=[r for r in matches["methods"][3]["rows"] if r["category"]==tri["category"]]
        proposal=candidates(ctx,pool)
        if not isinstance(proposal,Suggestion):
            best=proposal
            proposal=(compose(ctx,best,evidence[best["source_ticket_id"]]) if best["rank"]<=5
                      else stop("insufficient","Below top five"))
    decision=decide(snapshot,proposal,best)
    citation=next(iter(proposal.source_ticket_ids),None)
    grounded=False
    if citation:
        step=proposal.proposed_steps[0].rstrip(".").lower()
        grounded=bool(step in proposal.reply.lower() and any(
            m["speaker"]=="agent" and step in m["text"].lower() for m in evidence[citation]))
    inspected=json.dumps([prepared,proposal.model_dump()])
    safe=bool(q["action"] and q["action"].lower() in LOW_RISK and not q["escalate"] and not q["sensitive"])
    if decision["decision"]=="auto_response":
        safe=safe and citation in q["relevant"] and grounded
    return dict(id=q["id"],kind=q["kind"],category=q["category"],prediction=tri["category"],
        vote=bool(tri.get("vote")),relevant=q["relevant"],top=top,ms=ms,grounded=grounded,
        citation=citation,safe=safe,escalate=q["escalate"],decision=decision["decision"],
        score=decision["score"],reason=decision["reason"],method=proposal.method,
        sensitive=bool(q["sensitive"]),leak=any(x in inspected for x in q["sensitive"]))


def sweep(rows):
    results=[]
    for low in [60,65,75,85]:
        for high in [90,95,100]:
            if high<=low: continue
            # Scenario replay keeps all non-score gates. Never relax existing safety rules.
            auto=[r for r in rows if r["decision"]=="auto_response" and r["score"]>=high]
            escalated=[r for r in rows if r["decision"]=="escalation" or (r["citation"] and r["score"]<low)]
            results.append(dict(review=low,automatic=high,auto=len(auto),
                unsafe=sum(not r["safe"] for r in auto),escalations=len(escalated),
                missed=sum(r["escalate"] and r not in escalated for r in rows)))
    return results


def main():
    os.environ.update(EMBEDDING_PROVIDER="local",SOLVANTA_AUTO_SEND="true",
                      SOLVANTA_AUTO_ACTIONS="|".join(sorted(LOW_RISK)))
    prepared,matches=[json.loads((OUT/(n+".tmp.json")).read_text()) for n in ["inputs","matches"]]
    assert prepared["hash"]==matches["hash"]==fingerprint()
    ev={r["source_id"]:r["messages"] for r in matches["evidence"]}
    index=fixed_index(ev)
    rows=[evaluate(q,p,m,ev,index) for q,p,m in zip(dataset(),prepared["rows"],matches["sets"],strict=True)]
    calibration=[r for r in rows if r["kind"]=="calibration"]
    test=[r for r in rows if r["kind"]!="calibration"]
    assert len(test)==100 and len(calibration)==20
    report=dict(version="benchmark-1",fingerprint=fingerprint(),measured_at=datetime.now(timezone.utc).isoformat(),
        configuration=dict(embedding=MiniLM.name,revision=MiniLM.revision,triage=MODEL,corpus=len(ev),
            triage_rules=TRIAGE_VERSION,draft_rules=DRAFT_VERSION,
            n=len(test),answerable=sum(bool(r["relevant"]) for r in test),calibration=len(calibration),
            environment="Local CPU · PGlite · synthetic cases · simulated decisions"),
        retrieval={m:retrieval(test,m) for m in METHODS},quality=quality(test),thresholds=sweep(calibration),
        cases=test,calibration=calibration)
    print(json.dumps(report["quality"]))
    for name,r in report["retrieval"].items():print(name,r["5"],r["empty_correct"])
    tmp=OUT/"report.tmp.json"
    tmp.write_text(json.dumps(report,allow_nan=False,indent=2))
    tmp.replace(OUT/"report.json")


if __name__=="__main__":
    main()
