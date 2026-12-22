"""Summarize the lab's receipts without uploading, printing audio or reading credentials."""

import json
import statistics
import sys

from deploy import OUT


def summary(rows):
    cells = {}
    amount = counts = missing = 0
    if len({tuple(sorted(e["samples"].items())) for e in rows}) != 1:
        raise ValueError("different audio")
    for r in rows:
        key = r["mode"] + "_" + r["route"]
        d = cells.setdefault(key, {"n": 0, "ok": 0, "failed": [], "fields": {}})
        d["n"] += 1
        for usage in r.get("usage", []):
            if not usage:
                missing += 1
                continue
            tokens = [
                usage[t + "_tokens_details"][field + "_tokens"]
                for t in ("input", "output")
                for field in ("text", "audio")
            ]
            if sum(tokens) != usage["total_tokens"]:
                raise ValueError("unexpected modality")
            amount += sum(a * b for a, b in zip(tokens, (3.3, 27, 20, 107)))
            counts += 1
        if not r["ok"]:
            d["failed"].append(r.get("err", r.get("error", "incomplete")))
            continue
        d["ok"] += 1
        for field in (
            "ready",
            "first_ms",
            "cancel_ms",
            "local_ms",
            "follow_ms",
            "rtt",
            "lost",
            "jitter",
            "sdp_ms",
        ):
            if (val := r.get(field)) is not None:
                d["fields"].setdefault(field, []).append(val)
        if r["mode"] == "sdp" and r["route"] == "proxy":
            assert r["loopback"] and min(r["udp"].values()) > 1024
    for d in cells.values():
        for key, values in d["fields"].items():
            d["fields"][key] = [
                round(statistics.median(values), 1),
                min(values),
                max(values),
            ]
    return {
        "stats": "[median, min, max] successful sessions only",
        "cells": cells,
        "receipt_cny": round(amount / 1_000_000, 6),
        "with_usage": counts,
        "missing_usage": missing,
    }


if __name__ == "__main__":
    rows = []
    for name in sys.argv[1:]:
        if not name.isalnum():
            raise ValueError()
        rows.extend(
            json.loads((OUT / name / "results.json").read_text(encoding="utf8"))
        )
    print(json.dumps(summary(rows), ensure_ascii=False))
