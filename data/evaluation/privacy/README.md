# Privacy fixtures

These labeled English examples use fictional test information. Each text contains zero or more sensitive substrings in occurrence order and technical substrings to keep. Do not feed this file to historical ingestion.

From backend run `.\.venv\Scripts\python.exe -m scripts.evaluate_privacy`. The baseline uses the selected Presidio recognizers alone. The policy combines them with local rules. Exact span matches count for precision and recall. A larger replacement can protect a value but still miss its exact boundary. Leakage counts records retaining an entire labeled value in released text. Partial exposure can escape this metric. Blocked records release no text and count against preservation. The script also reports quarantines and synthetic marker checks.

This small development suite is used for regression and tuning. Some examples reuse fictional marker formats from the generator. It is not an independent estimate of production privacy or the Phase 13 RAG evaluation set.
