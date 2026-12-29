"""Extract evidence from ordered, sanitized historical turns only."""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field

VERSION = "thread-1"
FAIL = re.compile(r"\b(still|same problem|no change|didn't work|did not work|failed|came back|returned|reopen|not (?:fixed|resolved)|again after|crashes again|unresolved|but|however)\b", re.I)
SUCCESS = re.compile(
    r"(?:confirmed: the issue is resolved\.?|that worked[.!](?: Everything looks normal again on [^?!.]+[.]?)?"
    r"|(?:I checked again this afternoon\. )?fixed, thanks! Please close this case[.]?"
    r"|(?:the issue is )?(?:fixed|resolved|it works now)[.!]?)", re.I)
ACTION = re.compile(r"(?:^|[.!]\s+)(?:please |solution:\s*|resolution:\s*|try )([^?]+)$", re.I)
CAUSE = re.compile(r"^(?:confirmed root cause|root cause|the cause was)[: ]+([^?!]+?)(?:\.(?=\s|$)|$)", re.I)
GUESS = re.compile(r"^Our checks suggest (.+?)\.(?=\s|$)", re.I)


class Turn(BaseModel):
    id: str
    sequence_no: int
    speaker: Literal["customer", "agent"]
    text: str = Field(min_length=1)


class Thread(BaseModel):
    id: str
    revision: str
    details: str
    priority: Literal["low", "medium", "high", "critical"]
    source_status: str
    source_verified: bool
    verification_sequence: int | None
    messages: list[Turn] = Field(min_length=1, max_length=100)


def details(text):
    # Phase 5 stores seven newline-delimited fields. Never guess shifted fields.
    fields = text.split("\n")
    if len(fields) != 7:
        return {}
    subject, product, version, os, category, _, codes = fields
    try:
        values = json.loads(codes)
    except ValueError:
        values = []
    return dict(issue=subject, product=product or None, product_version=version or None,
                operating_system=os or None, category=category or None,
                error_codes=[v for v in values if isinstance(v, str) and
                             re.fullmatch(r"[A-Z0-9_.:-]{1,80}", v)] if isinstance(values, list) else [])


def extract(row):
    thread = Thread.model_validate(row)
    turns = sorted(thread.messages, key=lambda m: m.sequence_no)
    if [m.sequence_no for m in turns] != list(range(1, len(turns)+1)):
        raise ValueError("Incomplete thread")
    meta = details(thread.details)
    opening = next((m for m in turns if m.speaker == "customer"), None)
    evidence = {}
    failed = []
    action = cause = hypothesis = None

    def cite(field, msg):
        evidence.setdefault(field, []).append(msg.id)

    if opening:
        cite("symptoms", opening)
    # Each turn is a section. Carry the latest proposal across section boundaries.
    for msg in turns:
        text = msg.text.strip()
        if msg.speaker == "agent":
            fact = CAUSE.search(text)
            guess = GUESS.search(text)
            if fact and not re.search(r"\b(unknown|possible|may|might|suspected|likely|not|unclear)\b", fact[1], re.I):
                cause = fact[1]
                evidence["root_cause"] = [msg.id]
            if guess:
                hypothesis = guess[1]
                evidence["hypothesis"] = [msg.id]
            match = ACTION.search(text)
            if match and not re.match(r"(?:check the status|leave out|share|confirm|provide|send|let us know)\b", match[1], re.I):
                action = (match[1].strip(), msg)
            else:
                action = None
        elif FAIL.search(text):
            if action:
                failed.append(action[0])
                cite("failed_attempts", action[1])
                cite("failed_attempts", msg)
            elif re.match(r"I (?:tried|already|restarted|cleared)", text, re.I):
                failed.append(text)
                cite("failed_attempts", msg)
            action = None

    last = turns[-1]
    confirmation = last.text.strip().casefold()
    echoed = action and confirmation == (
        "confirmed: the issue is resolved. i followed your advice to " + action[0].casefold()
    )
    verified = bool(action and thread.source_verified and thread.source_status == "resolved"
                    and last.speaker == "customer" and thread.verification_sequence == last.sequence_no
                    and (echoed or SUCCESS.fullmatch(confirmation)) and not FAIL.search(last.text))
    if action:
        cite("resolution" if verified else "proposal", action[1])
    if last.speaker == "customer":
        cite("outcome", last)
    return dict(**{**meta, "issue": meta.get("issue") or (opening.text if opening else thread.details)},
                id=thread.id, revision=thread.revision, severity=thread.priority,
                symptoms=opening.text if opening else None, root_cause=cause, hypothesis=hypothesis,
                resolution=action[0] if verified else None, failed_attempts=failed,
                proposal=action[0] if action and not verified else None,
                verification=last.text if verified else None, is_verified=verified,
                provenance=evidence)
