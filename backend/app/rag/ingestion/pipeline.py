import csv
import json
import re
from collections import Counter

from fastapi import HTTPException
from pydantic import ValidationError

from app.rag.ingestion.parsers import LIMIT, parse_csv, parse_json
from app.schemas.ingestion import Historical, Issue, Preview


def source(row):
    value = row.get("source_ticket_id") if isinstance(row, dict) else None
    return value.strip() if isinstance(value, str) else ""


def prepare(raw: bytes, fmt: str):
    try:
        text = raw.decode("utf-8-sig")
        records = (parse_csv if fmt == "csv" else parse_json)(text)
    except (ValueError, csv.Error, RecursionError):
        raise HTTPException(422, "Invalid file. Check UTF-8 encoding, format and row structure.") from None
    if not 1 <= len(records) <= LIMIT:
        raise HTTPException(422, "Supply 1 to 500 tickets per file.")
    counts = Counter(map(source, records))
    valid, errors = [], []
    for position, row in enumerate(records, 1):
        try:
            if source(row) and counts[source(row)] > 1:
                errors.append(Issue(position=position, reason="Duplicate ticket ID"))
                continue
            ticket = Historical.model_validate(row)
            if any(not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", code) for code in ticket.error_codes):
                raise ValueError
            ticket.error_codes = sorted({code.upper() for code in ticket.error_codes})
            item = ticket.model_dump(mode="json")
            encoded = json.dumps(item, ensure_ascii=False)
            if "\\u0000" in encoded or len(encoded.encode()) > 256000:
                raise ValueError
            valid.append(item)
        except ValidationError as exc:
            # Never send a raw validation exception or a user-controlled key to the report.
            field = next(iter(exc.errors(include_input=False)[0]["loc"]), None)
            reason = f"Invalid {field}" if field in Historical.model_fields else "Check fields, order and verification"
            errors.append(Issue(position=position, reason=reason))
        except (ValueError, OverflowError):
            errors.append(Issue(position=position, reason="Invalid content or ticket too large"))
    preview = Preview(total=len(records), valid=len(valid), rejected=len(errors), errors=errors,
                      messages=sum(len(r["messages"]) for r in valid),
                      verified=sum(r["is_verified"] for r in valid))
    return preview, valid
