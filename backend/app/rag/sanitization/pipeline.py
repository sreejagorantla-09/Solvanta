"""Local-only analysis. Never log input, detected substrings or model exceptions."""
from collections import Counter
from functools import lru_cache
from threading import RLock

from .recognizers import TECH, RESIDUAL, SAFE_FIELD, matches

POLICY = "en-sm-3.8.0-r2"
LOCK = RLock()
LABELS = {"PERSON":"NAME", "IP_ADDRESS":"IP_ADDRESS", "PHONE_NUMBER":"PHONE",
          "CREDIT_CARD":"PAYMENT_CARD", "US_SSN":"GOVERNMENT_ID"}
SECRET = {"API_KEY", "ACCESS_TOKEN", "PASSWORD"}


@lru_cache(maxsize=1)
def engines():
    # Check for an installed model first. Avoid spaCy's automatic download path.
    import en_core_web_sm
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    from presidio_anonymizer import AnonymizerEngine

    if en_core_web_sm.__version__ != "3.8.0":
        raise RuntimeError("Unexpected model version")
    nlp = SpacyNlpEngine(models=[{"lang_code":"en", "model_name":"en_core_web_sm"}])
    nlp.nlp = {"en":en_core_web_sm.load(disable=["parser","tagger","lemmatizer","attribute_ruler"])}
    return AnalyzerEngine(nlp_engine=nlp, log_decision_process=False), AnonymizerEngine()


def detect(text, baseline=False):
    analyzer, _ = engines()
    hits = []
    for match in analyzer.analyze(text=text, language="en", entities=list(LABELS), score_threshold=0.35):
        value = text[match.start:match.end]
        if not baseline and match.entity_type == "PERSON" and TECH.fullmatch(value):
            continue
        hits.append((match.start, match.end, LABELS[match.entity_type]))
    if not baseline:
        hits.extend(matches(text))
    merged = []
    for start, end, label in sorted(hits, key=lambda hit:(hit[0], -(hit[1]-hit[0]))):
        if merged and start < merged[-1][1]:
            left, right, previous = merged.pop()
            merged.append((left, max(right,end), label if label in SECRET else previous))
        else:
            merged.append((start,end,label))
    return merged


def clean(text, baseline=False):
    from presidio_analyzer import RecognizerResult
    from presidio_anonymizer.entities import OperatorConfig

    if not isinstance(text,str) or not text.strip() or len(text)>20000 or "\x00" in text:
        raise ValueError("Unsupported text")
    spans = detect(text, baseline)
    if not spans:
        return text, spans
    results = [RecognizerResult(label,a,b,1.0) for a,b,label in spans]
    operators = {label:OperatorConfig("replace", {"new_value":"["+label+"]"}) for _,_,label in spans}
    return engines()[1].anonymize(text=text, analyzer_results=results, operators=operators).text, spans


def sanitize(text):
    with LOCK:
        try:
            output, spans = clean(text)
            counts = dict(Counter(label for _,_,label in spans))
            residual = SAFE_FIELD.sub(" ", output.replace('"[','[').replace("'[",'['))
            if RESIDUAL.search(residual) or list(matches(residual)):
                return dict(status="quarantined", text=None, counts=counts, reason="residual")
            return dict(status="passed", text=output, counts=counts, reason=None)
        except Exception:
            return dict(status="failed", text=None, counts={}, reason="processing_error")


def for_ai(record):
    """Only a current successful result may cross the future AI boundary."""
    if (record.get("status") != "passed" or not record.get("text")
            or record.get("policy_version") != POLICY):
        raise ValueError("No eligible sanitized record")
    return record["text"]
