import json
import os
from time import perf_counter
from hashlib import sha256
from scripts.build_benchmark import OUT, DATA
from app.rag.triage.pipeline import analyze
from app.rag.retrieval.pipeline import Search,prepare,scrub


def dataset():
    return sum([json.loads((OUT/(n+".json")).read_text()) for n in ["calibration","test"]],[])


def fingerprint():
    return sha256(json.dumps(dataset(),sort_keys=True).encode()+(DATA/"synthetic/historical_tickets.json").read_bytes()).hexdigest()


if __name__=="__main__":
    os.environ["EMBEDDING_PROVIDER"]="local"
    results=[]
    for q in dataset():
        source=dict(subject=q["text"],messages=[q["text"]],technical=q["technical"])
        tri=analyze(source)
        searches=[]
        for method in ["keyword","semantic","hybrid","metadata"]:
            start=perf_counter()
            try:
                args,hints=prepare(Search(text=q["text"],mode="hybrid" if method=="metadata" else method,
                                     metadata=method=="metadata",**(q["technical"] if method=="metadata" else {})))
            except ValueError:
                args,hints={},{}
            searches.append([args,hints,(perf_counter()-start)*1000])
        results.append(dict(id=q["id"],tri=tri,searches=searches))
        if len(results)%10==0: print("Prepared",len(results),flush=True)
    (OUT/"inputs.tmp.json").write_text(json.dumps(dict(hash=fingerprint(),rows=results)))
