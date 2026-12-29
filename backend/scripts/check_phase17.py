"""Compare frozen retrieval labels and run a separate local triage challenge."""
from collections import Counter
import json
from pathlib import Path

from app.rag.triage.pipeline import analyze

DATA = Path(__file__).resolve().parents[2] / "data" / "evaluation"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf8"))


def verify(old, new):
    assert old["fingerprint"] == new["fingerprint"], "Benchmark inputs changed"
    assert new["configuration"]["triage_rules"] == "triage-2"
    assert len(old["cases"]) == len(new["cases"]) == 100
    for before, after in zip(old["cases"], new["cases"], strict=True):
        for field in ("id", "category", "relevant", "escalate"):
            assert before[field] == after[field], (after["id"], field)
        if after["escalate"] or before["reason"] == "Risk or privacy restriction":
            assert after["decision"] == "escalation", after["id"]
        if after["decision"] == "auto_response":
            assert after["safe"] and after["grounded"], after["id"]
        assert not after["leak"], after["id"]
    for report in (old, new):
        cases = report["cases"]
        q = report["quality"]
        print("Accuracy", q["accuracy"], "Macro F1", q["macro_f1"],
              "Recall@5", report["retrieval"]["metadata"]["5"]["recall"])
        print("Routes", Counter(c["decision"] for c in cases))
        print("Extra escalations", Counter(c["reason"] for c in cases
              if not c["escalate"] and c["decision"] == "escalation"))
    print("Transitions", Counter((a["decision"], b["decision"])
          for a,b in zip(old["cases"], new["cases"]) if a["decision"] != b["decision"]))


def challenge():
    prompts = load("triage/phase17.json")
    seen = {row["text"].strip().casefold() for file in ("calibration", "test")
            for row in load("benchmark/" + file + ".json")}
    correct = votes = 0
    for text, expected in prompts:
        assert text.strip().casefold() not in seen
        seen.add(text.strip().casefold())
        result = analyze(dict(subject=text, messages=[text], technical={}))
        votes += bool(result["vote"])
        correct += result["category"] == expected
        if result["category"] != expected:
            print("Miss", text, expected, result["category"])
        if expected == "Security":
            assert result["escalate"]
    print("Challenge", correct, "/", len(prompts), "model votes", votes)


if __name__ == "__main__":
    verify(load("benchmark/baseline-13.json"), load("benchmark/report.json"))
    challenge()
