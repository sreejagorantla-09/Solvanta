import csv
import io
import json

from app.schemas.ingestion import Historical, Message

LIMIT = 500


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate keys")
    return result


def parse_json(text):
    records = json.loads(text, object_pairs_hook=unique_keys)
    if not isinstance(records, list):
        raise ValueError
    return records


def parse_csv(text):
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    fields = set(Message.model_fields)
    allowed = (set(Historical.model_fields) - {"messages"}) | fields
    header = reader.fieldnames or []
    if len(header) != len(set(header)) or not fields | {"source_ticket_id"} <= set(header) <= allowed:
        raise ValueError
    groups = {}
    for i, row in enumerate(reader):
        if i >= 10000 or None in row or None in row.values():
            raise ValueError
        message = {k:row.pop(k) for k in fields}
        key = row["source_ticket_id"].strip()
        group = groups.setdefault(key, (row, []))
        if group[0] != row:
            group[0]["inconsistent"] = True
        group[1].append(message)
        if len(groups) > LIMIT:
            raise ValueError
    records = []
    for meta, messages in groups.values():
        try:
            for msg in messages:
                msg["sequence_no"] = int(msg["sequence_no"])
            meta["verification_sequence"] = int(meta["verification_sequence"]) if meta.get("verification_sequence") else None
            meta["is_verified"] = {"true":True, "false":False}[meta["is_verified"].lower()]
            meta["error_codes"] = meta.get("error_codes","").split("|") if meta.get("error_codes") else []
            records.append(dict(meta, messages=messages))
        except (KeyError, ValueError):
            records.append({})
    return records
