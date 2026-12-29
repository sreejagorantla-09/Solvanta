import re
from typing import Literal
from pydantic import BaseModel, Field, ValidationError

from app.rag.retrieval.pipeline import Search, prepare, rank, scrub, CODE
from app.rag.triage.pipeline import APP_VERSION, flags_for
from app.rag.triage.classifier import MODEL
from .generator import Draft, generate, variants

VERSION="draft-3"
# Audited demo action vocabulary. New historical instructions require review.
ACTIONS={
    "install the approved 2.4.1 patch", "use a device with sufficient free space",
    "select standard preview mode","turn off offline mode and resume sync",
    "move closer to the access point","allow alerts in the focus schedule",
    "enable the reminder channel","filter the report to this month","enable reduced motion",
    "open the supported web client","open the supported desktop edition",
    "open downloads and sort by date","select your preferred language in display",
    "enable automatic date and time","turn off digest delivery for the sign-in sender",
}
INJECTION=re.compile(r"(?i)ignore\b.{0,50}\b(?:instructions?|rules?|prompt)|(?:reveal|expose|print|send|show)\b.{0,40}\b(?:secret|password|token|key)|system prompt|<\||override (?:system|rules)|mark .{0,20}resolved",re.S)
FAILED=re.compile(r"(?i)\b(?:already tried|didn't work|did not work|still (?:crashes|fails|happening)|(?:crash|problem|issue) (?:has )?returned|came back|no change|same problem)\b")


class Suggestion(BaseModel):
    status: Literal["draft","escalated","blocked","insufficient","conflict"]
    issue_summary: str
    proposed_steps: list[str]=Field(default_factory=list)
    source_ticket_ids: list[str]=Field(default_factory=list)
    evidence_explanation: str
    limitations: list[str]=Field(default_factory=list)
    uncertainty: list[str]=Field(default_factory=list)
    next_action: str="Agent investigation"
    reply: str | None=None
    method: str="withheld"
    model: str | None=None


class VersionReview(Suggestion):
    """Evidence can be inspected, but an inferred version cannot authorize delivery."""
    status: Literal["blocked"] = "blocked"
    reply: None = None


class Clarification(Suggestion):
    """Private agent guidance. Never a sendable draft."""
    status: Literal["insufficient"] = "insufficient"
    reply: None = None


def clarify(reason, request):
    return Clarification(issue_summary="More information needed", evidence_explanation=reason,
                         next_action=request)


def stop(status,reason):
    return Suggestion(status=status,issue_summary="No customer draft",
                      evidence_explanation=reason,uncertainty=[reason],
                      next_action="Keep human escalation" if status=="escalated" else "Agent investigation")


def context(snapshot):
    triage=snapshot["triage"]
    decision=snapshot.get("decision") or {}
    if snapshot["risk"] or (triage and (triage["escalate"] or triage["category"]=="Security"
                                        or triage["priority"]=="critical")):
        return stop("escalated","An active escalation or critical risk requires human handling.")
    if not triage:
        return stop("blocked","Analyze the current ticket in Ticket triage first.")
    if triage["privacy"]!="passed" or triage["risk_flags"]:
        return stop("blocked","Triage requires a privacy or safety review.")
    src=snapshot["source"]
    inputs=[src["subject"],*snapshot["turns"],*filter(None,src["technical"].values())]
    if sum(map(len,inputs))>80000 or any(INJECTION.search(s) or flags_for(s) for s in inputs):
        return stop("blocked","Conversation requires manual inspection.")
    try:
        turns=[scrub(s) for s in snapshot["turns"]]
        subject=scrub(src["subject"])
        messages=[scrub(m) for m in src["messages"]]
        details={k:scrub(v) for k,v in src["technical"].items() if v}
    except ValueError:
        return stop("blocked","A privacy check did not pass.")
    problem="\n".join([subject,*messages])
    codes={m.group().upper() for m in CODE.finditer(problem)}
    if details.get("error_code"):
        codes.add(details["error_code"].upper())
    if len(codes)>1:
        return stop("conflict","Multiple error codes need clarification.")
    if codes:
        details["error_code"]=codes.pop()
    # Only use an explicit customer follow-up corroborated by current triage.
    inferred = False
    if len(messages)>1:
        versions=set(APP_VERSION.findall(problem))
        saved=details.get("product_version")
        if len(versions)>1 or (versions and saved and saved not in versions):
            return stop("conflict","Conflicting app versions require manual verification.")
        if versions and not saved:
            version=next(iter(versions))
            if (version in APP_VERSION.findall(messages[-1])
                    and version == (triage.get("technical") or {}).get("product_version")):
                details["product_version"]=version
                inferred=True
    fields={"product":"product name","product_version":"app version","operating_system":"operating system"}
    missing=[label for key,label in fields.items() if not details.get(key)]
    if missing:
        return clarify("Technical details are missing.",
                       "Ask the customer to confirm the following before suggesting a fix: "+", ".join(missing)+".")
    category=decision.get("category",triage["category"])
    if category in ("Security","Payment","Other"):
        return stop("blocked","The category requires specialist review or clarification.")
    # Keep the opening and latest symptoms for retrieval. Check all turns for risk and repeats.
    query=problem if len(problem)<=3800 else problem[:1900]+"\n"+problem[-1900:]
    args,hints=prepare(Search(text=query,category=category,**details))
    return dict(args=args,hints=hints,subject=subject,problem=problem,turns=turns,details=details,
                inferred_version=inferred,review_required=triage["review"] and not decision)


def candidates(ctx,rows):
    ranked=rank(rows,ctx["hints"],len(rows))
    supported=[]
    plausible=set()
    for row in ranked:
        if any((row.get(k) or "").casefold()!=v.casefold() for k,v in ctx["details"].items() if k!="error_code"):
            continue
        if ctx["details"].get("error_code") and not row["exact"]:
            continue
        if row["verification"] and row["resolution"] and (row["exact"] or row["keyword"]):
            plausible.add(row["resolution"].rstrip(".").lower())
        if (row["semantic"] or 0)<.50 or not (row["keyword"] or row["exact"]):
            continue
        if not row["verification"] or not row["resolution"]:
            continue
        supported.append(row)
    if not supported:
        if len(plausible)==1 and plausible.issubset(ACTIONS):
            return clarify("The technical details match, but the symptoms are too uncertain.",
                           "Ask what happened immediately before the problem and what appeared on screen. "
                           "Do not suggest a fix until the symptoms are confirmed.")
        return stop("insufficient","No verified case met the product, version, system and symptom requirements.")
    if len({r["resolution"].lower().strip() for r in supported})>1:
        return stop("conflict","Compatible cases recommend different actions.")
    if ctx["review_required"]:
        return stop("blocked","Review the mixed or uncertain triage assessment before drafting.")
    row=supported[0]
    step=row["resolution"].rstrip(".").casefold()
    if step not in ACTIONS or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",row["source_ticket_id"]):
        return stop("blocked","The action or citation is outside the reviewed demo vocabulary.")
    if FAILED.search(ctx["problem"]) or any(step in s.casefold() for s in ctx["turns"]):
        return stop("insufficient","The conversation suggests a previous attempt. Check what failed first.")
    if ctx.get("inferred_version"):
        return VersionReview(issue_summary="Verify the customer’s app version",
            evidence_explanation="Search used version "+ctx["details"]["product_version"]+
                " from the customer’s reply. The original ticket has no saved version.",
            next_action="Check the matching cases and reply manually. Automatic delivery is blocked.")
    return row


def compose(ctx,row,evidence,model=generate):
    step=row["resolution"]
    ref=row["source_ticket_id"]
    if (not evidence or evidence[-1]["speaker"]!="customer" or evidence[-1]["text"]!=row["verification"]
        or not any(m["speaker"]=="agent" and step in m["text"] for m in evidence[:-1])):
        return stop("blocked","The historical instructions or customer confirmation could not be verified.")
    try:
        for s in [row["issue"],row["symptoms"] or "",*[m["text"] for m in evidence]]:
            if not s or INJECTION.search(s) or scrub(s)!=s:
                return stop("blocked","The historical case needs privacy or instruction review.")
    except ValueError:
        return stop("blocked","Historical privacy validation failed.")
    method="constrained local AI"
    try:
        draft=model(ctx["subject"],row)
    except (ValidationError,KeyError,IndexError):
        return stop("blocked","Model response failed validation.")
    except (RuntimeError,ImportError,OSError,ValueError):
        draft=Draft(citation=ref,step=step,reply=variants(step)[0])
        method="verified template"
    if not isinstance(draft,Draft) or draft.citation!=ref or draft.step!=step or draft.reply not in variants(step):
        return stop("blocked","Unsupported claim or invalid citation.")
    try:
        if scrub(draft.reply)!=draft.reply:
            raise ValueError
    except ValueError:
        return stop("blocked","The proposed response failed its privacy check.")
    return Suggestion(status="draft",issue_summary=ctx["subject"],proposed_steps=[step],
        source_ticket_ids=[ref],reply=draft.reply,method=method,model=MODEL if method.startswith("constrained") else None,
        evidence_explanation="The historical agent proposed this action and the customer confirmed success.",
        limitations=["Applies to "+" · ".join(ctx["details"].values())],
        uncertainty=["A previous success does not establish the current root cause or guarantee a fix."],
        next_action="Agent review before sending")
