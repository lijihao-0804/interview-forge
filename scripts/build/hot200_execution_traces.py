"""Record the published solutions on their checked ACM inputs for the static demos.

Run locally with python -m scripts.build.hot200_execution_traces. No code is
evaluated by the site or browser. A trace is published only after output verification.
"""
import itertools
import dis
import io
import json
import math
import os
import random
import sys
import tokenize
from collections import deque
from collections.abc import ValuesView
from pathlib import Path
from types import ModuleType

from scripts.check.check_hot200_acm_examples import (
    FENCE, ROOT, Interval, ListNode, Node, Point, run_reference, sections,
)


def snapshot(value, depth=0):
    if isinstance(value, ValuesView):
        value = list(value)
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return round(value, 7) if math.isfinite(value) else str(value)
    if isinstance(value, str):
        return value[:75] + ("…" if len(value) > 75 else "")
    if depth >= 2:
        if isinstance(value, (list, tuple, set, dict, deque)):
            return f"{type(value).__name__}({len(value)})"
        if hasattr(value, "val") and isinstance(value.val, (str, int, float)):
            return f"{type(value).__name__}({value.val})"
        return type(value).__name__
    if isinstance(value, dict):
        return {str(snapshot(k, depth + 1)): snapshot(v, depth + 1)
                for k, v in itertools.islice(value.items(), 8)} | ({"…": len(value)} if len(value) > 8 else {})
    if isinstance(value, (set, frozenset)):
        items = sorted((snapshot(item, depth + 1) for item in value), key=str)
        return {"$set": items[:32], "$size": len(items)}
    if isinstance(value, (list, tuple, deque)):
        if len(value) <= 32:
            return [snapshot(item, depth + 1) for item in value]
        indices = [*range(8), *range(len(value) - 4, len(value))]
        return {"长度": len(value), **{f"[{i}]": snapshot(value[i], depth + 1) for i in indices}}
    attrs = {k: snapshot(v, depth + 1) for k, v in vars(value).items()
             if not callable(v) and v is not None} if hasattr(value, "__dict__") else {}
    return attrs or type(value).__name__


def capture(path, sample, run, *, replayable=False):
    # Some recursive examples emit millions of events. Count those first and
    # replay with fresh inputs so only the 20 published snapshots need copying.
    filename = str(path)
    states = {}
    positions = set() if replayable else None
    count = 0

    def trace(frame, event, arg):
        nonlocal count
        if frame.f_code.co_filename != filename:
            return None
        if event in ("line", "return") and frame.f_code.co_flags & 1 and not frame.f_code.co_name.startswith("<"):
            count += 1
            if positions is not None and not positions:
                return trace
            # On Python 3.11 reading f_locals refreshes its insertion order.
            # Touch it at each event to keep the original variable display order.
            local_vars = frame.f_locals
            if positions is not None and count - 1 not in positions:
                return trace
            values = {k: snapshot(v) for k, v in local_vars.items()
                      if not callable(v) and not isinstance(v, ModuleType)}
            returning = event == "return"
            if returning:
                yielded = dis.opname[frame.f_code.co_code[frame.f_lasti]] == "YIELD_VALUE"
                values["产出" if yielded else "返回"] = snapshot(arg)
                returning = not yielded
            states[count - 1] = [frame.f_lineno, frame.f_code.co_name, values, returning]
        return trace

    previous = sys.gettrace()
    random_state = random.getstate()
    try:
        random.seed(0)
        sys.settrace(trace)
        actual = run()
        if not count:
            raise ValueError(f"{path}: empty execution")
        indices = sorted({round(i * (count - 1) / 19) for i in range(20)})
        if replayable:
            total = count
            count = 0
            positions = set(indices)
            random.seed(0)
            replayed = run()
            if count != total or replayed != actual:
                raise ValueError(f"{path}: execution changed between trace passes")
    finally:
        sys.settrace(previous)
        random.setstate(random_state)
    # Keep exact positions visible when long loops are sampled.
    return {"label": sample["name"], "input": sample["input"].strip(), "output": actual, "count": count,
            "steps": [[i + 1, *states[i]] for i in indices]}


def supplement(pid, path, code, sample):
    program = compile(code, str(path), "exec")

    def execute():
        env = dict(Node=Node, TreeNode=Node, ListNode=ListNode, Point=Point, Interval=Interval)
        exec(program, env)
        args = [json.loads(line) for line in sample["input"].splitlines()]
        return run_reference(pid, env, args)

    case = capture(path, sample, execute, replayable=True)
    actual, want = case["output"], json.loads(sample["expected"])
    if not (math.isclose(actual, want, abs_tol=1e-6) if pid == 774 else actual == want):
        raise ValueError(f"LC {pid}: {sample['name']} returned {actual!r}, expected {want!r}")
    return case


def publish(target, content):
    if "--check" in sys.argv:
        if target.read_text(encoding="utf-8") != content:
            raise ValueError(f"{target}: regenerate the published execution")
    elif not target.exists() or target.read_text(encoding="utf-8") != content:
        target.write_text(content, encoding="utf-8")


def multiline_statements(code, used):
    """Resolve continuation lines to the complete Python statement they belong to."""
    lines = code.splitlines()
    result = {}
    start = None
    for token in tokenize.generate_tokens(io.StringIO(code).readline):
        if token.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.COMMENT, tokenize.NL):
            continue
        if start is None:
            start = token.start[0]
        if token.type == tokenize.NEWLINE:
            end = token.start[0]
            if start < end:
                statement = "\n".join(lines[start - 1:end])
                for line in used.intersection(range(start, end + 1)):
                    result[line] = statement
            start = None
    return result


def publish_problem(folder, pid, title, code, cases):
    lines = code.splitlines()
    used = {step[1] for case in cases for step in case["steps"]}
    payload = {"id": pid, "title": title, "lines": {i: lines[i - 1].strip() for i in sorted(used)}, "cases": cases}
    if folder.parent.name == "hot200-extra":
        statements = multiline_statements(code, used)
        if statements:
            payload["statements"] = statements
    content = "window.Hot200Execution=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    publish(folder / f"{pid}.js", content)


def main():
    if os.environ.get("PYTHONHASHSEED") != "0":
        import subprocess
        return subprocess.call([sys.executable, "-m", "scripts.build.hot200_execution_traces", *sys.argv[1:]],
                               env={**os.environ, "PYTHONHASHSEED": "0"})
    folder = ROOT / "books/hot200-extra/executions"
    folder.mkdir(exist_ok=True)
    entries = json.loads((ROOT / "data/acm/hot200-extra.json").read_bytes())
    for entry in entries:
        pid = int(entry["id"].split("-")[1])
        path = ROOT / f"books/hot200-extra/solutions/{pid}.md"
        code = FENCE.search(sections(path.read_text(encoding="utf-8-sig"))["Python"])[2]
        cases = [supplement(pid, path, code, sample) for sample in entry["samples"]]
        publish_problem(folder, pid, entry["title"], code, cases)
    from scripts.build.hot100_acm import CURRICULUM, _run_test, public_case
    from scripts.build.build_html_site import VISUAL_EMBEDS
    folder = ROOT / "books/hot100/executions"
    folder.mkdir(exist_ok=True)
    original_cases = 0
    public_outputs = {
        int(row["id"].split("-")[1]): {
            sample["input"].strip(): json.loads(sample["expected"]) for sample in row["samples"]
        } for row in json.loads((ROOT / "data/acm/hot100.json").read_bytes())
    }
    # The curriculum also contains supplementary interview questions. Only
    # the original Hot 100 bank has a corresponding interactive route.
    routes = {"/".join([file, query.get("mode", ""), query.get("panel", "")]): int(Path(source).name[:4])
              for source, (file, query) in VISUAL_EMBEDS.items() if "/03-题解/" in source}
    if len(routes) != len(public_outputs) or set(routes.values()) != public_outputs.keys():
        raise ValueError("Every original problem must have a distinct visual route")
    for pid in public_outputs:
        item = CURRICULUM[pid]
        cases = []
        for test in item["tests"]:
            _, sample = public_case(pid, test, item["code"])
            # Deep-chain stress tests remain in the curriculum suite. A phone
            # viewport needs readable examples, including small edge cases.
            if max(len(sample["input"]), len(sample["expected"])) > 650:
                continue
            def checked_output():
                _run_test(pid, test)
                return json.loads(sample["expected"])
            case = capture(f"<python-hot100-{pid}>", sample, checked_output)
            outputs = public_outputs[pid]
            if case["input"] in outputs and case["output"] != outputs[case["input"]]:
                raise ValueError(f"LC {pid}: {case['label']} conflicts with another output for this input")
            outputs[case["input"]] = case["output"]
            cases.append(case)
        if not cases:
            raise ValueError(f"LC {pid}: no readable execution examples")
        original_cases += len(cases)
        publish_problem(folder, pid, item["title"], item["code"], cases)
    publish(folder / "routes.js", "window.Hot100ExecutionRoutes=" +
            json.dumps(routes, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + ";\n")
    print(f"{len(entries) + len(public_outputs)} algorithms, "
          f"{sum(len(e['samples']) for e in entries) + original_cases} checked input traces")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
