"""Fresh local-only cases. Never mark a missing terminal as a completed proof."""

import json
import sqlite3
from contextlib import closing

from tools.if_eval_v3.batch import require


def verify_terminal(folder, rows, proof, hub, roster):
    require(len(rows) == len(hub.sent) == len(set(hub.sent)) == 6 and len(proof) == 2, "count")
    require(len({r["subject_id"] for r in proof}) == 2, "isolation")
    for i, row in enumerate(rows):
        path = folder / row["case_key"]
        e = json.loads((path / "evidence.json").read_bytes())
        require(e["peer_receipt_denied"] and e["peer_history_denied"], "isolation")
        if i < 4:
            require(row["status"] == "failed" and row["error"] == "no_terminal", "status")
            require("proof.json" not in row["files"] and not e["answer"], "no_success")
            info = e["failure"]
            require(info["visible"] and info["refund_notice"] and not info["retry_visible"], "notice")
            require(info["status"] == "interrupted" and info["reason"] == "coach_empty", "category")
            require(info["assistant_count"] == 0 and info["attempts"] == 1, "duplicate")
            require(info["quota_state"] == "refunded" and "failure.png" in row["files"], "quota")
            record = json.loads((path / "failure-binding.json").read_bytes())
            require(record["run_id"] in hub.details and "final_sha256" not in record, "scope")
            require("answerFrame" not in e["timings_ms"] and "renderFrame" not in e["timings_ms"], "phantom")
        else:
            t = e["timings_ms"]
            require(row["status"] == "ok" and e["replay_identical"] and "六十分钟" in e["answer"], "replay")
            require(t["firstDelta"] <= t["answerFrame"] < t["done"] <= t["finalFrame"], "clock")
    for _, name in roster.accounts:
        with closing(sqlite3.connect(roster.users / name / "hot100-study.db")) as db:
            require(db.execute("SELECT SUM(used) FROM ai_chat_daily_quota").fetchone()[0] == 1, "quota")
            states = db.execute("SELECT status,quota_state,attempt_count FROM chat_request_ledger ORDER BY rowid")
            require(states.fetchall() == [("interrupted", "refunded", 1)] * 2 + [("completed", "charged", 1)], "ledger")
