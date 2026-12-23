"""Publish dashboard links only for problems with a native judge fixture."""
import json


def dashboard_acm_ids(root, bank):
    filename = {"hot100": "hot100.json", "hot200": "hot200-extra.json"}[bank]
    rows = json.loads((root / "data/acm" / filename).read_text(encoding="utf-8"))
    ids = []
    for row in rows:
        prefix, _, suffix = row["id"].partition("-")
        if prefix != bank or not suffix.isascii() or not suffix.isdecimal():
            raise ValueError(f"Invalid ACM identifier in {filename}")
        ids.append(int(suffix))
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate ACM identifier in {filename}")
    return json.dumps(sorted(ids), separators=(",", ":"))
