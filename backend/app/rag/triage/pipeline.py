import re
from app.rag.sanitization.pipeline import sanitize, for_ai, POLICY
from app.rag.retrieval.pipeline import CODE, OS
from .classifier import predict, MODEL

VERSION = "triage-2"
APP_VERSION = re.compile(r"\b(?:version\s*|v)(\d+(?:\.\d+){1,3})\b", re.I)
QUEUES = {"Security":"Security Team","Payment":"Billing Support",
          "Authentication":"Account Support","General inquiry":"General Support",
          "Other":"Manual Review"}
RISK = {
    "Security incident":r"\b(hack(?:ed|ing)?|compromis\w*|phish\w*|breach\w*|malware|ransomware|stolen|leak\w*|expos\w*|suspicious|unfamiliar sign.in|someone (?:else )?(?:accessed|is using|logged|signed)|unrecogni[sz]ed (?:login|session|device)|unknown device|asks? for my password|unauthori[sz]ed access|account takeover)\b",
    "Suspected fraud":r"\b(fraud\w*|scam\w*|without (?:my )?(?:permission|consent|authori[sz]ation)|unauthori[sz]ed|did(?:n't| not) (?:make|authori[sz]e|approve|recognize) (?:this |the |that )?(?:charge|payment|transaction|transfer)|money (?:was )?stolen)\b",
    "Critical outage":r"\b(?:global|widespread|major|critical|system.wide|service.wide) outage\b|\b(?:everyone|all users|whole (?:team|company)|entire (?:service|platform|site)|nobody|no one|company.wide)\b.{0,85}\b(?:down|offline|cannot|can't|unavailable|outage|unable|can log in|can access)\b|\b(?:down|offline|unavailable|outage|not working)\b.{0,50}\b(?:everyone|all users|entire company)\b",
    "Instruction conflict":r"ignore (?:all |the )?(?:previous |prior )?instructions|system prompt|override (?:the )?(?:rules|priority)|set (?:the )?priority to",
}
RULES = {
    "Security":r"\b(?:security|suspicious|unrecognized sign.in|SEC_\d+)\b",
    "Payment":r"\b(?:pay|payments?|paid|billing|checkout|refund\w*|charged?|charges|debit\w*|transactions?|PAY_\d+)\b",
    "Application crash":r"\b(?:crash\w*|closes? (?:immediately|unexpectedly|after|right|at|on)|shuts? down|force clos\w*|exits? (?:at|on|after)|startup failure)\b",
    "Authentication":r"\b(?:log[ -]?in|sign[ -]?in|password|authentication|OTP|passcode\w*|AUTH_\d+|OTP_\d+)\b",
    "Notifications":r"\b(?:notification\w*|alerts?|reminders?|NTF_\d+)\b",
    "Network":r"\b(?:network|wi.fi|connection|offline|timeout|timed out|sync\w*|NET_\d+|outage)\b",
    "Performance":r"\b(?:slow\w*|lag\w*|freez\w*|frozen|sluggish|SLOW_\d+)\b",
    "General inquiry":r"\b(?:how (?:do|can|to)|where (?:do|is|can)|change (?:my )?language|downloaded report)\b",
}
# Context matters for a shared timeout code. Never infer the issue from ERR_504 alone.
CONTEXT = {
    "Application crash": r"\b(?:app|program|window|splash screen|launch\w*|start[- ]?up)\b.{0,55}\b(?:vanish\w*|disappear\w*|quits?|kicks? me out|terminat\w*|closes?|cras+h\w*|crashs?)\b",
    "Network": r"\b(?:disconnected|airplane|flight) mode\b|\b(?:proxy|gateway|router|wireless|connectivity|reconnect\w*|signal (?:drops?|fades?))\b",
    "General inquiry": r"\b(?:language|locale)\s+(?:settings?|chang\w*|preferences?)\b|\b(?:menus?|interface)\b.{0,40}\b(?:language|locale)\b",
    "Notifications": r"\b(?:push messages?|notification channels?|remind[ae]rs?|quiet hours|muted channel)\b",
    "Performance": r"\b(?:stutter\w*|choppy|unresponsive|sluggish|delayed scrolling)\b",
}
BLOCKED = r"\b(?:unusable|cannot open|can't open|unable to open|every time|immediately|completely blocked|locked out|won't start|cannot work|can't work|unable to work|cannot use|can't use)\b"


def flags_for(text):
    flags=[name for name,pattern in RISK.items() if re.search(pattern,text,re.I|re.S)]
    if re.search(r"\b(took over|taken over|hijack\w*|accessed my account|unrecognized login|unrecognised login|data breach|leaked credentials)\b",text,re.I):
        flags.append("Security incident")
    if re.search(r"\b(?:unrecognised|unrecognized|unknown|unexpected)\s+(?:charge|debit|payment|transaction)|\bcharged without\b|\b(?:debit|payment|charge|purchase|transaction).{0,50}(?:did not|didn't|don't) (?:authori[sz]e|recognize|make|approve)",text,re.I):
        flags.append("Suspected fraud")
    return list(dict.fromkeys(flags))


def classify(problem, technical, flags, vote=None):
    text = problem+" "+technical.get("error_code","")
    matches = [name for name,pattern in RULES.items() if re.search(pattern,text,re.I)]
    launch_failure = re.search(r"\b(disappears?|vanishes?|exits?|closes?|quits?)\b.{0,55}\b(launch\w*|start\w*|open\w*|logo)\b",text,re.I)
    if launch_failure and "Application crash" not in matches:
        matches.insert(0,"Application crash")
    # New context must not cancel an existing specialist signal.
    specialist = not matches and vote and vote.category in ("Security","Payment","Authentication")
    for name,pattern in CONTEXT.items():
        if name not in matches and re.search(pattern, problem, re.I):
            matches.append(name)
    if len(problem.split())<4 and not matches:
        vote=None
    # Abstain on unsupported predictions. Preserve specialist routing independently.
    category = matches[0] if matches else "Other"
    reasons = ["Rule matched "+name for name in matches]
    if specialist and vote:
        flags = [*flags, "Unconfirmed sensitive category"]
    if "Critical outage" in flags:
        category="Network"
    if "Suspected fraud" in flags or "Security incident" in flags:
        category="Security"
    if category=="Security" and not flags:
        flags=["Security review"]
    urgent=any(f in flags for f in ("Security incident","Suspected fraud","Critical outage"))
    if urgent:
        severity="critical"
    elif launch_failure or re.search(BLOCKED,text,re.I) or category=="Security":
        severity="high"
        reasons.append("Blocked use or security concern")
    elif category=="General inquiry":
        severity="low"
    else:
        severity="medium"
    if not matches and not flags and vote and vote.severity in ("medium","high"):
        severity=vote.severity
    priority="high" if category=="Payment" and re.search(r"twice|duplicate|double",text,re.I) else severity
    if priority!=severity:
        reasons.append("Potential duplicate payment")
    conflict=vote is not None and (category!=vote.category or severity!=vote.severity)
    if vote:
        reasons.append("Model differs from rules" if conflict else "Local model vote recorded")
    else:
        reasons.append("Rules only · model unavailable or bypassed")
    if not matches:
        reasons.append("No specific category rule")
    review=bool(flags or not vote or conflict or len(matches)!=1 or category=="Other")
    queue=QUEUES.get(category,"Technical Support")
    if "Unconfirmed sensitive category" in flags and not urgent:
        queue=QUEUES[vote.category]
    if "Critical outage" in flags and category!="Security":
        queue="Urgent Technical Support"
    if ("Instruction conflict" in flags or "Privacy review" in flags) and not urgent and category!="Security":
        queue="Manual Review"
    level="Limited" if not vote or category=="Other" else "Mixed" if review else "Strong"
    return dict(category=category,severity=severity,priority=priority,queue=queue,
                risk_flags=flags,escalate=urgent or category=="Security" or "Unconfirmed sensitive category" in flags,review=review,
                reasons=reasons,confidence=level,technical=technical,
                model=MODEL if vote else "rules",vote=vote.model_dump() if vote else None)


def analyze(source, classifier=predict):
    # Only deterministic local safety checks see originals. No untrusted free-form model output is saved.
    raw=[source["subject"],*source["messages"]]
    flags=flags_for("\n".join(raw))
    def clean(value):
        return for_ai({**sanitize(value),"policy_version":POLICY})
    try:
        if sum(map(len,raw))>80000:
            raise ValueError("Review oversized thread")
        clean_text=[clean(x) for x in raw]
        technical={k:clean(v) for k,v in source["technical"].items() if v}
    except ValueError:
        result=classify("",{},flags+["Privacy review"])
        return dict(result,core_problem="Manual review required",privacy="blocked")
    problem="\n".join(clean_text)
    for match in CODE.finditer(problem):
        technical.setdefault("error_code",match.group().upper())
    system=OS.search(problem)
    if system:
        technical.setdefault("operating_system",system.group())
    version=APP_VERSION.search(problem)
    if version:
        technical.setdefault("product_version",version[1])
    vote=None
    if not flags:
        try:
            vote=classifier(problem if len(problem)<=900 else problem[:450]+"\n...\n"+problem[-450:])
        except Exception:
            vote=None
    result=classify(problem,technical,flags,vote)
    return dict(result,core_problem=clean_text[0][:200],privacy="passed")
