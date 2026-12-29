"""Run with python -m scripts.evaluate_privacy from backend."""
from collections import Counter
from pathlib import Path
import json
from time import perf_counter

from app.rag.sanitization.pipeline import clean, engines, sanitize

DATA = Path(__file__).resolve().parents[2]/"data"


def evaluate(cases, baseline):
    tp = fp = fn = leaks = sensitive = kept = total = blocked = 0
    misses = []
    start = perf_counter()
    for i, case in enumerate(cases,1):
        text = case["text"]
        expected = set()
        start_at = {}
        for word in case["sensitive"]:
            a = text.index(word, start_at.get(word,0))
            start_at[word] = a+len(word)
            expected.add((a,a+len(word)))
        output, spans = clean(text, baseline)
        predicted = {(a,b) for a,b,_ in spans}
        tp += len(expected & predicted)
        fp += len(predicted-expected)
        fn += len(expected-predicted)
        if not baseline:
            result = sanitize(text)
            if result["status"] != "passed":
                blocked += 1
                output = ""
            else:
                output = result["text"]
        if expected:
            sensitive += 1
            if any(word in output for word in case["sensitive"]):
                leaks += 1
                misses.append(i)
        kept += sum(word in output for word in case["keep"])
        total += len(case["keep"])
    print("baseline" if baseline else "policy", dict(tp=tp,fp=fp,fn=fn,
          precision=round(tp/(tp+fp),4),recall=round(tp/(tp+fn),4),f1=round(2*tp/(2*tp+fp+fn),4),
          leaks=leaks, sensitive_cases=sensitive, missed_cases=misses, preserved=kept,
          technical_values=total, blocked=blocked, evaluation_seconds=round(perf_counter()-start,3)))


if __name__=="__main__":
    start = perf_counter()
    engines()
    print("load seconds", round(perf_counter()-start,3))
    cases = json.loads((DATA/"evaluation/privacy/privacy_test_cases.json").read_text(encoding="utf8"))
    for baseline in (True,False):
        evaluate(cases,baseline)
    print("Challenge suite")
    evaluate(json.loads((DATA/"evaluation/privacy/challenge.json").read_text(encoding="utf8")),False)
    rows = json.loads((DATA/"synthetic/historical_tickets.json").read_text())
    start = perf_counter()
    counts, outcomes, metadata = Counter(), Counter(), Counter()
    markers = ["Mira Example", "mira@example.com", "202-555-0148", "DEMO-ACCT-3812",
               "14 Fiction Lane", "Testville", "TEST-CARD-0000", "DEMO_NOT_A_REAL_KEY_0001",
               "DEMO_INVALID_TOKEN_001"]
    remaining = Counter()
    technical = Counter()
    for row in rows:
        for message in row["messages"]:
            result = sanitize(message["body"])
            outcomes[result["status"]] += 1
            counts.update(result["counts"])
            output = result["text"] or ""
            for i, marker in enumerate(markers):
                if marker in output:
                    remaining[i] += 1
            for word in [row["product"],row["operating_system"],*row["error_codes"]]:
                if word in message["body"]:
                    technical["expected"] += 1
                    technical["preserved"] += int(word in output)
    print(outcomes, counts, "ms/message",round(1000*(perf_counter()-start)/sum(outcomes.values()),2))
    print("Technical checks",technical,"remaining synthetic marker indices",remaining)
    for row in rows:
        text = "\n".join([row[key] for key in ("subject","product","product_version","operating_system",
                                                   "category","subtype")] + [json.dumps(row["error_codes"])])
        metadata[sanitize(text)["status"]] += 1
    print("Ticket details",metadata)
