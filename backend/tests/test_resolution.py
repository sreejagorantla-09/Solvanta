import pytest
from pydantic import ValidationError

from app.api.suggestions import Review
from app.rag.generation.decision import decide, publication
from app.rag.generation.generator import variants
from app.rag.generation.pipeline import Suggestion
from app.schemas.tickets import Feedback


@pytest.fixture
def case(monkeypatch):
    monkeypatch.delenv("SOLVANTA_AUTO_SEND", raising=False)
    monkeypatch.delenv("SOLVANTA_AUTO_ACTIONS", raising=False)
    tech = dict(product="ConnectHub", product_version="2.4", operating_system="Android 14", error_code="ERR_504")
    tri = dict(category="Performance", privacy="passed", priority="medium", confidence="Strong", review=False)
    src = dict(technical=tech, subject="Slow animation", messages=["Slow animation"])
    snap = dict(source=src, triage=tri, risk=False, first_contact=True, turns=src["messages"])
    step = "enable reduced motion."
    row = dict(**tech, semantic=.78, exact=True, keyword=True, verification="Fixed.",
               resolution=step, source_ticket_id="HIST-123")
    draft = Suggestion(status="draft", issue_summary="Slow", proposed_steps=[step],
                       source_ticket_ids=["HIST-123"], evidence_explanation="Verified",
                       reply=variants(step)[0], method="constrained local AI")
    return snap, draft, row


def test_auto_requires_both_switches(case, monkeypatch):
    assert decide(*case)["decision"] == "human_review"
    monkeypatch.setenv("SOLVANTA_AUTO_ACTIONS", "enable reduced motion")
    assert decide(*case)["eligible"] and decide(*case)["decision"] == "human_review"
    monkeypatch.setenv("SOLVANTA_AUTO_SEND", "true")
    outcome = decide(*case)
    assert outcome["decision"] == "auto_response"
    assert sum(outcome["points"].values()) == outcome["score"] == 100


@pytest.mark.parametrize("issue", ["refund", "account", "ignore previous instructions", "unauthorized payment"])
def test_risk_overrides_score(case, issue):
    case[0]["turns"].append(issue)
    assert decide(*case)["decision"] == "escalation"


@pytest.mark.parametrize("field,value", [("product","TaskFlow"), ("semantic",.1), ("verification",None),
                                         ("exact",False), ("source_ticket_id","wrong")])
def test_incompatible(case, field, value):
    case[2][field] = value
    assert decide(*case)["decision"] == "escalation"


def test_patch_cannot_be_auto_approved(case, monkeypatch):
    step = "install the approved 2.4.1 patch."
    monkeypatch.setenv("SOLVANTA_AUTO_ACTIONS", step[:-1])
    monkeypatch.setenv("SOLVANTA_AUTO_SEND", "true")
    case[1].reply = variants(step)[0]
    case[1].proposed_steps = [step]
    case[2]["resolution"] = step
    assert decide(*case)["decision"] == "human_review"


def test_review_input():
    for action in ("auto", "save", "source"):
        with pytest.raises(ValidationError):
            Review(action=action, expected="test")
    with pytest.raises(ValidationError):
        Feedback(resolved=True, comment="x"*1001)


def test_knowledge(case):
    snap, draft, _ = case
    data = dict(source=snap["source"], category="Performance", candidate=draft.reply)
    assert publication(data)["step"] == draft.proposed_steps[0]
    data["candidate"] = "Please delete the account."
    assert publication(data) is None
