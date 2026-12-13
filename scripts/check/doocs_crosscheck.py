"""Cross-check this repository's Python reference against doocs/leetcode's independent Python solution.

    python -m scripts.check.doocs_crosscheck
    python -m scripts.check.doocs_crosscheck --report logs/doocs.jsonl

Both implementations are wired through the same ``run_reference`` adapter and
compared on every published catalog sample.  Disagreements are printed for human
review (they may be multi-answer problems, or genuine bugs in either side).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.check.fuzz_hot200 import (  # noqa: E402
    ACM_CATALOG, build_paths, close, doocs_code, env_for, ours_code,
)
from scripts.check.native_acm_python import run_reference  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    rows = json.loads(ACM_CATALOG.read_text(encoding="utf-8"))
    paths = build_paths()
    report = args.report.open("w", encoding="utf-8") if args.report else None
    available = missing = tested = 0
    mismatches, errors = [], []
    for row in rows:
        pid = int(row["id"].split("-")[1])
        doocs = doocs_code(pid, paths)
        if not doocs:
            missing += 1
            continue
        available += 1
        try:
            env_ours = env_for(ours_code(pid), pid)
            env_doocs = env_for(doocs, pid)
        except Exception as exc:  # noqa: BLE001
            errors.append({"pid": pid, "stage": "compile", "error": repr(exc)[:200]})
            continue
        for i, sample in enumerate(row["samples"]):
            argv = [json.loads(line) for line in sample["input"].rstrip("\n").split("\n")]
            try:
                got_ours = run_reference(pid, env_ours, json.loads(json.dumps(argv)))
            except Exception as exc:  # noqa: BLE001
                errors.append({"pid": pid, "case": i, "stage": "ours", "error": repr(exc)[:120]})
                continue
            try:
                got_doocs = run_reference(pid, env_doocs, json.loads(json.dumps(argv)))
            except Exception as exc:  # noqa: BLE001
                errors.append({"pid": pid, "case": i, "stage": "doocs", "error": repr(exc)[:120]})
                continue
            tested += 1
            if not close(got_ours, got_doocs):
                mismatches.append({"pid": pid, "case": i, "name": sample.get("name"),
                                   "ours": got_ours, "doocs": got_doocs})
    if report:
        for item in mismatches + errors:
            report.write(json.dumps(item, ensure_ascii=False) + "\n")
        report.close()
    print(json.dumps({"doocs_available": available, "doocs_missing": missing,
                      "cases_tested": tested, "mismatches": len(mismatches),
                      "errors": len(errors)}, ensure_ascii=False))
    for m in mismatches[:40]:
        print(f"MISMATCH {m['pid']} case {m['case']} {m['name']}: ours={str(m['ours'])[:70]} doocs={str(m['doocs'])[:70]}")
    for e in errors[:40]:
        print(f"ERROR {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
