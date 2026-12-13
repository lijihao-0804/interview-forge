"""Differential fuzzing and case harvesting for Hot 200.

Compares this repository's published Python reference against the independent
doocs/leetcode Python implementation on shape-aware random inputs.  Cases where
both agree are trustworthy and can be appended to ``data/acm/hot200-extra.json``
(``--harvest``); disagreements are reported for human review.

    python -m scripts.check.fuzz_hot200 --pid 250 --cases 80
    python -m scripts.check.fuzz_hot200 --report logs/fuzz.jsonl
    python -m scripts.check.fuzz_hot200 --harvest --add 5
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import ssl
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build.build_hot200_extra import FENCE, sections  # noqa: E402
from scripts.check.native_acm_python import (  # noqa: E402
    Interval, ListNode, Node, Point, run_reference,
)

CACHE = ROOT / "logs" / "doocs"
PATH_CACHE = ROOT / "logs" / "doocs_paths.json"
ACM_CATALOG = ROOT / "data/acm/hot200-extra.json"
MANIFEST = ROOT / "data/hot200-extra.json"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0"

# Design / interactive / codec / nested-list / multi-valid-encoding problems need
# a bespoke operation driver; fuzz their numeric cousins only.
SKIP = {
    244, 251, 271, 281, 288, 308, 346, 348, 353, 359, 362, 379, 428, 431, 716,  # design
    277, 702, 1274, 1236, 489,                                                    # interactive
    339, 364, 759,                                                                # adapter-only types
    471,                                                                          # multiple valid encodings
}


# Problems where arbitrary well-shaped input is a legal instance, so an agreed
# differential case is safe to harvest.  Constraint-strict problems (sorted
# arrays, even counts, fixed formats) are fuzzed for bug detection but not
# harvested, because an invalid instance makes the two implementations diverge.
SAFE = {
    # general binary trees (any tree shape is a legal instance)
    250, 298, 314, 333, 366,
    # grids / character boards (any content is a legal instance)
    296, 317, 361, 711, 750, 286,
    # loose containers / strings
    186, 249, 266, 267, 325, 358, 408, 465, 280,
    # non-negative integer parameters (sanitised below)
    246, 247, 276, 340, 351, 1259,
    # constraint-aware generators below produce legal instances
    243, 245, 248, 252, 253, 259, 261, 293, 294, 302, 356, 360, 774, 1176,
}


def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    return urllib.request.urlopen(req, timeout=60, context=CTX).read().decode("utf-8", "replace")


def build_paths() -> dict[int, str]:
    if PATH_CACHE.exists():
        return {int(k): v for k, v in json.loads(PATH_CACHE.read_text(encoding="utf-8")).items()}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    buckets = sorted({p["id"] // 100 * 100 for p in manifest})
    mapping = {}
    for base in buckets:
        b = f"{base:04d}-{base+99:04d}"
        try:
            html = http_get(f"https://github.com/doocs/leetcode/tree/main/solution/{b}")
        except Exception:  # noqa: BLE001
            continue
        for m in re.finditer(r'"path":"(solution/' + b + r'/(\d{4})\.[^"]*)"', html):
            mapping[int(m.group(2))] = m.group(1)
    PATH_CACHE.parent.mkdir(parents=True, exist_ok=True)
    PATH_CACHE.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
    return mapping


def doocs_code(pid: int, paths: dict[int, str]) -> str | None:
    cache = CACHE / f"{pid}.py"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    folder = paths.get(pid)
    if not folder:
        return None
    try:
        text = http_get("https://raw.githubusercontent.com/doocs/leetcode/main/"
                        + urllib.request.quote(folder) + "/Solution.py")
    except Exception:  # noqa: BLE001
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text


def env_for(code: str, pid: int) -> dict:
    env = {"Node": Node, "TreeNode": Node, "ListNode": ListNode, "Point": Point, "Interval": Interval}
    futures = re.findall(r"(?m)^from __future__ import .+$", code)
    body = re.sub(r"(?m)^from __future__ import .+$", "", code)
    prelude = (
        "from typing import *\nfrom collections import *\n"
        "from math import inf, gcd, sqrt, log, factorial, comb, perm, isclose\n"
        "from itertools import pairwise, permutations, combinations, accumulate, groupby, product\n"
        "from functools import lru_cache, cache, reduce\n"
        "from bisect import bisect_left, bisect_right, insort\n"
        "from heapq import heappush, heappop, heapify\n"
        "import math, heapq, bisect, functools, itertools, collections\n"
    )
    exec(compile("\n".join(futures) + "\n" + prelude + body, f"<{pid}>", "exec"), env)  # noqa: S102
    return env


def ours_code(pid: int) -> str:
    src = ROOT / f"books/hot200-extra/solutions/{pid}.md"
    return FENCE.search(sections(src.read_text(encoding="utf-8-sig"))["Python"])[2]


def close(a, b, tol=1e-6) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or math.isclose(a, b, abs_tol=tol, rel_tol=tol)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k], tol) for k in a)
    return a == b


# ---------------------------------------------------------------- generation
def rand_int(rng, observed):
    choices = [0, 1, -1, 2, 3, 5, observed, observed - 1, observed + 1]
    if abs(observed) <= 20:
        choices += [rng.randint(-8, 12)]
    return rng.choice(choices)


def rand_str(rng, observed: str):
    observed = observed if isinstance(observed, str) else ""
    if observed.isdigit():
        return "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 6)))
    alpha = "ab" if observed and set(observed) <= set("ab") else "abc"
    presets = ["", "a", "aa", "ab", observed, observed[::-1] if observed else "a"]
    return rng.choice(presets + ["".join(rng.choice(alpha) for _ in range(rng.randint(1, 8)))])


def rand_tree(rng, n_min=0, n_max=8):
    n = rng.randint(n_min, n_max)
    if n == 0:
        return []
    vals = [rng.randint(-3, 6) for _ in range(n)]
    arr = [vals[0]]
    slots = [0]
    i = 1
    while i < n and slots:
        slots.pop(0)
        for _ in range(2):
            if i < n and rng.random() < 0.85:
                arr.append(vals[i]); i += 1
                slots.append(len(arr) - 1)
            else:
                arr.append(None)
    while arr and arr[-1] is None:
        arr.pop()
    return arr


def rand_grid(rng, sample):
    flat = [x for row in sample for x in row] if sample else []
    rows = rng.randint(1, 4)
    cols = rng.randint(1, 4)
    if flat and all(isinstance(x, str) for x in flat):
        chars = sorted(set(flat)) or ["0", "1"]
        return [[rng.choice(chars) for _ in range(cols)] for _ in range(rows)]
    domain = {0, 1}
    try:
        if flat and set(flat) - {0, 1}:
            domain = set(flat) | set(range(-2, 6))
    except TypeError:
        domain = {0, 1}
    return [[rng.choice(list(domain)) for _ in range(cols)] for _ in range(rows)]


TREE_PIDS = {250, 270, 272, 285, 298, 314, 333, 366, 426, 742, 776}


def gen_arg(rng, v, pid, idx):
    if pid in TREE_PIDS and idx == 0:
        return rand_tree(rng)
    if isinstance(v, bool):
        return rng.choice([True, False])
    if isinstance(v, int):
        return rand_int(rng, v)
    if isinstance(v, float):
        return round(rng.uniform(-2, 5), 3)
    if isinstance(v, str):
        return rand_str(rng, v)
    if isinstance(v, dict):
        return v
    if isinstance(v, list):
        if any(x is None for x in v):
            return rand_tree(rng)
        if v and all(isinstance(x, list) for x in v):
            return rand_grid(rng, v)
        if v and all(isinstance(x, str) for x in v):
            return [rand_str(rng, rng.choice(v)) for _ in range(rng.randint(0, 5))]
        if v and all(isinstance(x, int) for x in v):
            domain = [0, 1] if set(v) <= {0, 1} else sorted(set(v) | set(range(-4, 10)))
            return [rng.choice(domain) for _ in range(rng.randint(0, 8))]
        return v
    return v


# Per-problem small overrides for constraint-heavy inputs.
def gen_args(rng, pid, seed_args):
    if pid == 186:
        return [" ".join(rand_str(rng, "a") for _ in range(rng.randint(1, 4)))]
    if pid in (246, 247):
        return [rng.choice([0, 1, 2, 3, 4, 6, 8, 10])]
    if pid == 1259:
        return [rng.choice([0, 2, 4, 6, 8, 10, 12])]
    if pid == 276:
        return [rng.randint(1, 7), rng.randint(1, 4)]
    if pid == 351:
        return [rng.randint(1, 9), rng.randint(1, 9)]
    if pid == 340:
        return [rand_str(rng, "a"), rng.randint(0, 3)]
    if pid in (252, 253):
        return [[[a, a + rng.randint(1, 10)] for a in (rng.randint(0, 15) for _ in range(rng.randint(0, 5)))]]
    if pid == 259:
        return [[rng.randint(-5, 8) for _ in range(rng.randint(0, 7))], rng.randint(-5, 10)]
    if pid == 267:
        return [rand_str(rng, "a")]
    if pid in (293, 294):
        return ["".join(rng.choice("+-") for _ in range(rng.randint(0, 9)))]
    if pid == 360:
        arr = sorted(rng.randint(-8, 8) for _ in range(rng.randint(0, 7)))
        return [arr, rng.choice([-2, -1, 0, 1, 2]), rng.randint(-5, 5), rng.randint(-5, 5)]
    if pid == 356:
        return [[[rng.randint(-3, 3), rng.randint(-3, 3)] for _ in range(rng.randint(0, 5))]]
    if pid == 465:
        return [[rng.randint(-5, 10) for _ in range(rng.randint(0, 7))]]
    if pid == 280:
        return [[rng.randint(-5, 8) for _ in range(rng.randint(0, 8))]]
    if pid == 286:
        return [rand_grid(rng, seed_args[0])]
    if pid == 1176:
        n = rng.randint(1, 8)
        return [[rng.randint(-5, 10) for _ in range(n)], rng.randint(1, n), rng.randint(-5, 10), rng.randint(5, 20)]
    if pid == 245:
        base = [rand_str(rng, "ab") for _ in range(rng.randint(1, 4))]
        if rng.random() < 0.5:
            word = rand_str(rng, "ab")
            return [base + [word, word], word, word]  # equal words need two occurrences
        while len(set(base)) < 2:
            base.append(rand_str(rng, "ab"))
        word1, word2 = rng.sample(sorted(set(base)), 2)
        return [base, word1, word2]
    if pid == 243:
        words = [rand_str(rng, "ab") for _ in range(rng.randint(2, 6))]
        return [words, words[0], words[-1]]
    if pid == 248:
        lo = rng.randint(0, 200)
        return [str(lo), str(rng.randint(lo, 400))]
    if pid == 302:
        rows, cols = rng.randint(1, 4), rng.randint(1, 4)
        img = ["".join(rng.choice("01") for _ in range(cols)) for _ in range(rows)]
        if "1" not in "".join(img):
            img[0] = "1" + img[0][1:]
        return [img, rng.randint(0, rows - 1), rng.randint(0, cols - 1)]
    if pid == 261:
        n = rng.randint(1, 6)
        return [n, [[rng.randint(0, n - 1), rng.randint(0, n - 1)] for _ in range(rng.randint(0, n))]]
    if pid == 774:
        n = rng.randint(1, 6)
        return [sorted(rng.sample(range(0, 20), n)), rng.randint(0, 5)]
    return [gen_arg(rng, v, pid, i) for i, v in enumerate(seed_args)]


def run_case(pid, env, args):
    return run_reference(pid, env, json.loads(json.dumps(args)))


def fuzz_pid(pid, row, paths, cases):
    doocs = doocs_code(pid, paths)
    if not doocs:
        return {"pid": pid, "status": "no_doocs", "tested": 0, "mismatch": [], "agreed": []}
    try:
        env_ours = env_for(ours_code(pid), pid)
        env_doocs = env_for(doocs, pid)
    except Exception as exc:  # noqa: BLE001
        return {"pid": pid, "status": "compile", "error": repr(exc)[:160], "tested": 0, "mismatch": [], "agreed": []}
    rng = random.Random(pid * 131 + 7)
    seed_args = [json.loads(line) for line in row["samples"][0]["input"].rstrip("\n").split("\n")]
    tested, mismatch, agreed = 0, [], []
    for _ in range(cases):
        args = gen_args(rng, pid, seed_args)
        try:
            a = run_case(pid, env_ours, args)
        except Exception:  # noqa: BLE001
            continue
        try:
            b = run_case(pid, env_doocs, args)
        except Exception:  # noqa: BLE001
            continue
        tested += 1
        try:
            dump_a = json.dumps(a, ensure_ascii=False, allow_nan=False)
        except Exception:  # noqa: BLE001
            continue
        if len(dump_a) > 20000:
            continue
        stdin = "".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n" for x in args)
        if len(stdin.encode()) > 8192:
            continue
        if close(a, b):
            agreed.append({"input": stdin, "expected": dump_a})
        else:
            mismatch.append({"args": args, "ours": a, "doocs": b})
    return {"pid": pid, "status": "ok", "tested": tested, "mismatch": mismatch, "agreed": agreed}


MARKER = "__FUZZ_RESULT__"


def run_worker(pid: int, cases: int) -> int:
    rows = json.loads(ACM_CATALOG.read_text(encoding="utf-8"))
    by_pid = {int(r["id"].split("-")[1]): r for r in rows}
    result = fuzz_pid(pid, by_pid[pid], build_paths(), cases)
    sys.stdout.write("\n" + MARKER + json.dumps(result, ensure_ascii=False) + "\n")
    return 0


def isolated_fuzz(pid: int, cases: int, timeout: int) -> dict:
    """Run one problem in its own process so a pathological random input cannot hang the sweep."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "scripts.check.fuzz_hot200", "--worker", str(pid), "--cases", str(cases)],
            capture_output=True, text=True, timeout=timeout, cwd=str(ROOT),
        )
    except subprocess.TimeoutExpired:
        return {"pid": pid, "status": "timeout", "tested": 0, "mismatch": [], "agreed": []}
    for line in (proc.stdout or "").splitlines():
        if line.startswith(MARKER):
            return json.loads(line[len(MARKER):])
    return {"pid": pid, "status": "error", "error": (proc.stderr or "")[-200:], "tested": 0, "mismatch": [], "agreed": []}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, action="append", default=[])
    parser.add_argument("--worker", type=int)
    parser.add_argument("--cases", type=int, default=60)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--harvest", action="store_true")
    parser.add_argument("--add", type=int, default=5, help="max generated cases per problem")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.worker is not None:
        return run_worker(args.worker, args.cases)
    rows = json.loads(ACM_CATALOG.read_text(encoding="utf-8"))
    by_pid = {int(r["id"].split("-")[1]): r for r in rows}
    selected = sorted(set(args.pid) or (set(by_pid) - SKIP))
    report = args.report.open("w", encoding="utf-8") if args.report else None
    total_mismatch = total_tested = harvested = 0
    for pid in selected:
        if pid not in by_pid:
            continue
        result = isolated_fuzz(pid, args.cases, args.timeout)
        total_tested += result["tested"]
        total_mismatch += len(result["mismatch"])
        line = f"{pid}: {result['status']} tested={result['tested']} mismatch={len(result['mismatch'])}"
        if result["status"] in {"compile", "error", "timeout"}:
            line += f" ({result.get('error', '')})"
        print(line, flush=True)
        for m in result["mismatch"][:3]:
            print(f"   MISMATCH {pid} args={json.dumps(m['args'], ensure_ascii=False)[:120]} ours={str(m['ours'])[:70]} doocs={str(m['doocs'])[:70]}", flush=True)
        if report:
            report.write(json.dumps(result, ensure_ascii=False) + "\n")
            report.flush()
        if args.harvest and result["status"] == "ok" and pid in SAFE:
            existing = {s["input"] for s in by_pid[pid]["samples"]}
            added = 0
            for case in result["agreed"]:
                if case["input"] in existing:
                    continue
                by_pid[pid]["samples"].append({
                    "name": f"随机校验用例 {added + 1}", "input": case["input"],
                    "expected": case["expected"], "source": "generated",
                })
                existing.add(case["input"])
                added += 1
                if added >= args.add:
                    break
            harvested += added
    if report:
        report.close()
    print(json.dumps({"selected": len(selected), "tested": total_tested,
                      "mismatch": total_mismatch, "harvested": harvested}, ensure_ascii=False))
    if args.harvest:
        ACM_CATALOG.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
