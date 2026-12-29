"""Keep complaint text out of URLs, logs, response details and stored history."""
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.rag.embeddings.provider import configured, embed
from app.rag.sanitization.pipeline import POLICY, for_ai, sanitize
from app.schemas.tickets import Category, Priority
from app.services.knowledge import VERSION

CODE = re.compile(r"(?<![\w.:-])[a-z][a-z0-9]*[_:-][a-z0-9_-]*\d[a-z0-9_-]*(?![\w:-]|\.\w)", re.I)
MASK = re.compile(r"\[[A-Z_]+\]")
PRODUCTS = ("TaskFlow", "ShopSphere", "PayBridge", "CloudVault", "ConnectHub")
OS = re.compile(r"\b(Android|Windows|iOS|macOS|Linux)(?:\s+\d+(?:\.\d+)*)?\b", re.I)
MIN_COSINE = 0.30
CONTEXT = {
    "Application crash": r"\b(?:crash(?:ed|es|ing)?|(?:closes?|quits?|exits?|shuts? down) (?:at|on|after|during|unexpectedly|suddenly))\b",
    "Payment": r"\b(?:checkout|payments?|charged|charges|billing|debit)\b",
    "Network": r"\b(?:sync(?:ing|hronization)?|wi-?fi|connectivity)\b",
    "Authentication": r"\b(?:log[ -]?in|password reset|authentication|passcodes?)\b",
}


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(default="", max_length=4000)
    mode: Literal["hybrid","semantic","keyword","exact"] = "hybrid"
    limit: int = Field(default=5, ge=1, le=10, strict=True)
    product: str = Field(default="", max_length=120)
    product_version: str = Field(default="", max_length=80)
    operating_system: str = Field(default="", max_length=120)
    category: Category | None = None
    severity: Priority | None = None
    error_code: str = Field(default="", max_length=80, pattern=r"^[A-Za-z0-9_.:-]*$")
    metadata: bool = True

    @model_validator(mode="after")
    def enough_input(self):
        if not self.text and not self.error_code:
            raise ValueError("Missing input")
        return self


def scrub(text):
    result = sanitize(text)
    return for_ai({**result, "policy_version":POLICY})


def prepare(search):
    text = MASK.sub(" ",scrub(search.text)).strip() if search.text else ""
    filters = {}
    for key in ("product","product_version","operating_system","category","severity","error_code"):
        value = getattr(search,key)
        if not value:
            continue
        if key not in ("category","severity") and scrub(value) != value:
            raise ValueError("Unsafe filter")
        filters[key] = value.upper() if key=="error_code" else value
    codes = sorted({m.group().upper() for m in CODE.finditer(text)} | set([filters["error_code"]] if "error_code" in filters else []))
    if len(codes)>20 or (search.mode=="exact" and not codes):
        raise ValueError("Invalid code query")
    words = CODE.sub(" ",text).strip(" \n.,!?")
    if not codes and not re.search(r"\w",words):
        raise ValueError("No searchable input")
    mode = search.mode
    if not words and codes and mode=="hybrid":
        mode="exact"
    query = text or " ".join(codes)
    args = dict(engine=VERSION, filters=filters,
                codes=codes if mode in ("hybrid","exact") else [],
                query_text=query if mode in ("hybrid","keyword") else "")
    if mode in ("hybrid","semantic"):
        provider = configured()
        args.update(model=provider.name,revision_tag=provider.revision,
                    query_vector=json.dumps(embed([query],provider)[0].tolist(),allow_nan=False))
    hints = {}
    if search.metadata:
        products = [p for p in PRODUCTS if re.search(r"\b"+p+r"\b",text,re.I)]
        systems = {m.group().lower() for m in OS.finditer(text)}
        if len(products)==1:
            hints["product"]=products[0]
        if len(systems)==1:
            hints["operating_system"]=systems.pop()
        version = re.search(r"\b(?:version\s*|v|"+ "|".join(p+r"\s+" for p in PRODUCTS)+r")(\d+\.\d+(?:\.\d+)*)\b",text,re.I)
        if version:
            hints["product_version"]=version[1]
        # A single explicit symptom family can disambiguate shared codes.
        # Mixed complaints and unfamiliar categories stay open for staff review.
        families=[key for key,pattern in CONTEXT.items() if re.search(pattern,text,re.I)]
        if len(families)==1 and "category" not in filters and mode!="exact":
            hints["category"]=families[0]
    return args, hints


def compatibility(row, hints):
    adjustment = 0.0
    notes = []
    for key, wanted in hints.items():
        actual = row.get(key)
        label = key.replace("_"," ")
        if not actual:
            notes.append("Unknown "+label)
            adjustment -= .001
        elif actual.casefold()==wanted.casefold():
            notes.append("Matching "+label)
            adjustment += .002
        elif key=="operating_system" and actual.split()[0].casefold()==wanted.split()[0].casefold():
            notes.append("Same system family · check version")
        elif key=="category" and actual=="Other":
            # An uncategorized case must still describe the identified symptom.
            description = f"{row.get('issue','')} {row.get('symptoms','')}"
            if not re.search(CONTEXT[wanted],description,re.I):
                return None, []
            notes.append("Symptom present · category unspecified")
        elif key in ("product","operating_system","category"):
            return None, []
        else:
            notes.append("Different "+label+" · review compatibility")
            adjustment -= .002
    return adjustment,notes


def rank(rows, hints, limit):
    # Each channel gives identical ranks to identical scores. In particular all
    # exact code hits tie, so UUID ordering never decides their contribution.
    candidates = {}
    for row in rows:
        if not row.get("is_verified"):
            continue
        bonus, notes = compatibility(row,hints)
        if bonus is None:
            continue
        candidates[row["id"]] = dict(row, adjustment=bonus, reasons=notes, ranks={}, rrf=0.)
    for key in ("semantic","keyword","exact"):
        def score(row):
            return row[key] or 0
        previous = None
        for pos,row in enumerate(sorted(candidates.values(),key=score,reverse=True),1):
            value = score(row)
            if value<=0 or (key=="semantic" and value<MIN_COSINE):
                break
            if value!=previous:
                place=pos
            previous=value
            row["ranks"][key]=place
            row["rrf"]+=1/(60+place)
            row["reasons"].append({"semantic":"Similar complaint","keyword":"Matching terms",
                                   "exact":"Exact error code"}[key])
    results = [r for r in candidates.values() if r["ranks"]]
    for row in results:
        row["score"]=row["rrf"]+row["adjustment"]
    results.sort(key=lambda r:(-r["score"],r["source_ticket_id"]))
    return [dict(r,rank=i) for i,r in enumerate(results[:limit],1)]
