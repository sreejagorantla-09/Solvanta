"""Bounded, contextual detectors. Offsets refer to the input, never to logs."""
import re

RULES = {
    "EMAIL": r"(?<![\w.+-])[\w.+-]{1,100}(?:@|\s{0,6}(?:\[at\]|\(at\))\s{0,6})[\w-]{1,64}(?:(?:\.|\s{0,6}(?:\[dot\]|\(dot\))\s{0,6})[\w-]{1,64}){1,8}",
    "PHONE": r"(?<!\w)(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]?\d{3}[ .-]\d{4}\b|\b(?:phone|mobile|call|tel)\s*[:=]?\s*(?P<value>\+?\d(?:[ ().-]{0,3}\d){8,14})",
    "ACCOUNT_ID": r"\b(?:DEMO-)?(?:ACCT|CUSTOMER|USR)-[A-Z0-9_-]{3,80}\b",
    "PAYMENT_CARD": r"\bTEST-CARD-\d+\b|(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)",
    "BANK_ACCOUNT": r"\b(?:bank account|iban|routing number)(?: number)?\s*[:=#]?\s*(?P<value>[a-z0-9-]{5,34})",
    "GOVERNMENT_ID": r"\b(?:aadhaar|aadhar|pan|ssn)(?: number)?\s*[:=#]?\s*(?P<value>\d{4}[ -]?\d{4}[ -]?\d{4}|[a-z]{5}\d{4}[a-z]|\d{3}-\d{2}-\d{4})\b",
    "ADDRESS": r"\b\d{1,6}\s+(?:[\w'-]{1,30}\s+){1,5}(?:street|avenue|lane|road|boulevard|drive|st|rd|ave)\b(?:,\s*[\w-]+){0,3}",
    "NAME": r"(?i:\b(?:my name is|i am|contact|regards,|name:))\s+(?P<value>[A-ZÀ-Þ][^\W\d_'-]*(?:[ '-][A-ZÀ-Þ][^\W\d_]*){0,3})",
    "ACCESS_TOKEN": r"\bbearer\s+(?P<value>[^\s,;\"']+)|\beyJ[\w-]+\.[\w-]+\.[\w-]+",
    "API_KEY": r"\b(?:sk-|sb_secret_|ghp_)[\w-]{8,}",
}
PATTERNS = [(name, re.compile(pattern, 0 if name == "NAME" else re.I)) for name, pattern in RULES.items()]
PATTERNS.append(("NAME", re.compile(
    r"\b(?:caller is|my name is|customer name:|full name:)\s+"
    r"(?P<value>[^\W\d_]{2,40}(?:[ '-](?!(?:and|on|from|with|using|has|is)\b)[^\W\d_]{2,40}){0,3})", re.I)))
ASSIGN = re.compile(r"""(?ix)\b(?P<key>api[ _-]?key|password|passwd|pwd|(?:access[ _-]?|refresh[ _-]?)?token|client[ _-]?secret|secret|authorization)\b["']?\s*(?:[:=]|\bis\b)\s*(?P<value>"[^"\n]*"|'[^'\n]*'|[^\s,;]+)""")
RESIDUAL = re.compile(r"(?i)@|\[at\]|\b(?:api[ _-]?key|password|passwd|pwd|secret|token|authorization|bearer)\b\s*[\x22']?\s*(?:[:=]|\bis\b)?\s*(?:[\w+/-]{2,})|-----BEGIN .*PRIVATE KEY-----")
SAFE_FIELD = re.compile(r"""(?ix)\b(?:api[ _-]?key|password|passwd|pwd|client[ _-]?secret|secret|(?:access[ _-]?|refresh[ _-]?)?token|authorization)\b["']?\s*(?:[:=]|\bis\b)\s*(?:bearer\s+)?\[(?:PASSWORD|ACCESS_TOKEN|API_KEY)\]|\bbearer\s+\[ACCESS_TOKEN\]""")
TECH = re.compile(r"(?i)(?:TaskFlow|CloudVault|PayBridge|ConnectHub|ShopSphere|(?:Android|Windows|iOS|macOS|Chrome|HTTP)(?: \d+)?|(?:Ticket )?SOL-\d+|(?:app|logs?|debug|error|server)\.(?:json|log|txt|csv)|Email|[A-Z]+[_-]\d+|\d+(?:\.\d+){1,2}|(?:\d+ )?GB RAM)")


def matches(text):
    for kind, pattern in PATTERNS:
        for match in pattern.finditer(text):
            span = match.span("value") if match.groupdict().get("value") else match.span()
            if kind != "NAME" or not TECH.fullmatch(text[slice(*span)]):
                yield (*span, kind)
    for match in ASSIGN.finditer(text):
        key = re.sub("[ _-]", "", match["key"].lower())
        label = "PASSWORD" if key in ("password", "passwd", "pwd") else (
            "API_KEY" if key == "apikey" else "ACCESS_TOKEN")
        if match["value"].lower() != "bearer":
            a,b = match.span("value")
            if text[a] in ("'", '"') and text[b-1] == text[a] and b-a>2:
                a,b = a+1,b-1
            yield (a,b,label)
