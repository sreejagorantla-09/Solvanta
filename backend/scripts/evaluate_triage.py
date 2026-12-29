"""Run from backend using python -m scripts.evaluate_triage. Synthetic data only."""
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from app.rag.triage.pipeline import analyze
from app.rag.triage.classifier import predict

import sys
filename="check.json" if "--check" in sys.argv else "cases.json"
cases=json.loads((Path(__file__).resolve().parents[2]/"data/evaluation/triage"/filename).read_text())
for name,model in [("rules",lambda _:None),("hybrid",predict)]:
    results=[]
    durations=[]
    for i,(text,category,priority,risk) in enumerate(cases):
        start=perf_counter()
        row=analyze({"subject":text,"messages":[],"technical":{}},model)
        durations.append(perf_counter()-start)
        results.append(row)
        if (row["category"],row["priority"],row["escalate"])!=(category,priority,risk):
            print(i+1,row["category"],row["priority"],row["escalate"])
    print(name,"n",len(cases),"votes",sum(bool(r["vote"]) for r in results),
          "mean seconds",round(mean(durations),3))
    for key,index in [("category",1),("priority",2),("escalate",3)]:
        pairs=[(x[index],y[key]) for x,y in zip(cases,results)]
        labels={a for a,b in pairs}
        def f1(label):
            return 2*sum(a==b==label for a,b in pairs)/sum(int(a==label)+int(b==label) for a,b in pairs)
        print(key,"accuracy",round(mean(a==b for a,b in pairs),3),
              "macro F1",round(mean(map(f1,labels)),3))
        if key=="escalate":
            print("risk recall",mean(b for a,b in pairs if a))
