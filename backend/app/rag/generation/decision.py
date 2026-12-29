"""Provisional evidence points, never a probability."""
import os
import re
from .generator import variants
from .pipeline import ACTIONS, FAILED, INJECTION, Clarification, VersionReview
from app.rag.triage.pipeline import flags_for
from app.rag.retrieval.pipeline import scrub

# Each entry is deliberately narrow. Installation, account and billing actions are excluded.
LOW_RISK = {"select standard preview mode", "enable reduced motion",
            "open downloads and sort by date", "filter the report to this month"}
SENSITIVE = re.compile(r"\b(refund|payment|chargeback|bank|card|password|account|fraud|breach|secret|token|unauthori[sz]ed|delete|wipe|command|production|transfer|credentials?)\b", re.I)


def sensitive(text):
    return bool(SENSITIVE.search(text) or INJECTION.search(text) or flags_for(text))


def decide(snap, suggestion, selected):
    tri = snap.get("triage") or {}
    status = suggestion.status
    parts = {}

    def result(route, reason):
        return dict(decision=route, reason=reason, points=parts, score=sum(parts.values()),
                    eligible=False, policy="provisional-2")

    if snap["risk"] or tri.get("escalate") or tri.get("risk_flags") or tri.get("privacy") == "blocked":
        return result("escalation", "Risk or privacy restriction")
    src = snap["source"]
    tech = src["technical"]
    if (tri.get("category") in ("Security", "Payment", "Authentication")
            or any(sensitive(x) for x in [src["subject"], *snap["turns"], *filter(None, tech.values())])):
        return result("escalation", "Sensitive case requires a specialist")
    if isinstance(suggestion, VersionReview):
        return result("human_review","App version supplied in a follow-up")
    if status == "blocked" and (not tri or suggestion.evidence_explanation.startswith("Review the mixed")):
        return result("human_review", "Complete the triage review first")
    if isinstance(suggestion, Clarification):
        # A support agent must ask the question. Never assign evidence points or send it.
        if (snap.get("first_contact") and len(snap["turns"]) == 1
                and tri.get("privacy") == "passed" and tri.get("priority") in ("low","medium")
                and tri.get("category") in ("Application crash","Network","Notifications","Performance","General inquiry")
                and not FAILED.search(src["subject"]+"\n"+snap["turns"][0])):
            return result("human_review", "Agent clarification required")
        return result("escalation", "Insufficient evidence requires specialist review")
    if status != "draft" or not selected:
        return result("escalation", suggestion.evidence_explanation)
    row = selected
    step = row["resolution"]
    if (not step or not row["verification"] or step.rstrip(".").lower() not in ACTIONS
            or suggestion.source_ticket_ids != [row["source_ticket_id"]]
            or suggestion.proposed_steps != [step] or suggestion.reply not in variants(step)
            or any(not tech.get(k) or tech[k].lower() != (row.get(k) or "").lower()
                   for k in ("product", "product_version", "operating_system"))
            or (tech.get("error_code") and not row["exact"])):
        return result("escalation", "Incompatible or unsupported evidence")
    semantic = row["semantic"] or 0
    if semantic < .50 or not (row["exact"] or row["keyword"]):
        return result("escalation", "Weak retrieval")
    # compose has checked the historical turns. candidates has rejected conflicting actions.
    parts.update(relevance=20 if semantic >= .75 else 15 if semantic >= .60 else 10,
                 code=15 if row["exact"] else 0, product=15, version=10, system=10,
                 verified=15, grounded=10, consistent=5)
    if sum(parts.values()) < 65:
        return result("escalation", "Score below 65")
    action = step.rstrip(".").lower()
    approved = {s.strip() for s in os.getenv("SOLVANTA_AUTO_ACTIONS", "").split("|")}
    eligible = (snap.get("first_contact") and sum(parts.values()) >= 90 and action in LOW_RISK & approved
                and tri.get("confidence") == "Strong" and not tri.get("review")
                and tri.get("priority") in ("low", "medium") and tri.get("privacy") == "passed"
                and tri.get("category") in ("General inquiry", "Performance", "Notifications")
                and bool(tech.get("error_code")) and len(snap["turns"]) == 1
                and suggestion.method == "constrained local AI")
    if eligible:
        enabled = os.getenv("SOLVANTA_AUTO_SEND") == "true"
        return {**result("auto_response" if enabled else "human_review",
                         "Approved low-risk instruction" if enabled else "Automatic delivery disabled"),
                "eligible": True}
    return result("human_review", "Agent approval required by score, scope or action policy")


def publication(snapshot):
    """Build a minimal normalized case from an explicitly confirmed resolution."""
    if not snapshot.get("candidate"):
        return None
    source = snapshot["source"]
    message = snapshot["candidate"]
    step = next((a for a in sorted(ACTIONS) if message in variants(a + ".") + variants(a)
                 or message.casefold() == "please " + a + "."), None)
    if not step or snapshot["category"] in ("Security", "Authentication", "Payment", "Other"):
        return None
    raw = dict(subject=source["subject"], symptoms=source["messages"][0], **source["technical"])
    if any(not raw.get(k) for k in ("product", "product_version", "operating_system")):
        return None
    try:
        if any(sensitive(v) or "\n" in v or "\r" in v for v in raw.values() if v):
            return None
        clean = {k: scrub(v) if v else "" for k, v in raw.items()}
    except ValueError:
        return None
    return dict(**clean, step=step + ".", category=snapshot["category"])
