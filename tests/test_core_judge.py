"""Core-code (LeetCode-style) judging: catalog stubs, wrapping and submit flow."""
import json
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from interview_forge.api.routers import practice
from interview_forge.services import core_judge, native_acm

ROOT = Path(__file__).resolve().parents[1]
STUBS = {r["id"]: r for r in json.loads((ROOT / "data/acm/hot200-core.json").read_text(encoding="utf-8"))}


def test_core_catalog_covers_every_hot200_problem():
    ids = {p["id"] for p in json.loads((ROOT / "data/hot200-extra.json").read_text(encoding="utf-8"))}
    assert set(STUBS) == {f"hot200-{pid}" for pid in ids}
    for row in STUBS.values():
        assert row["stub_python"].strip() and row["stub_java"].strip()
        compile(row["stub_python"], "<stub>", "exec")  # must parse
        assert "class " in row["stub_java"]
    assert core_judge.problem("hot200-186")["judge_mode"] == "core"
    assert core_judge.problem("hot100-1") is None


def test_python_wrapping_runs_a_reference_solution():
    entry = native_acm.problem("hot200-186")
    solution = "class Solution:\n    def reverseWords(self, s):\n        s[:] = ' '.join(reversed(''.join(s).split()))\n"
    program = core_judge.build_program("hot200-186", "python", solution)
    assert "run_reference" in program
    sample = entry["samples"][0]
    proc = subprocess.run([sys.executable, "-X", "utf8", "-c", program], input=sample["input"],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    assert native_acm.matches(proc.stdout.strip(), sample["expected"], entry["checker"])


def test_recursion_is_allowed_in_python_solutions():
    """A recursive Python solution must judge correctly; recursion is not banned."""
    entry = native_acm.problem("hot200-250")
    solution = (
        "class Solution:\n"
        "    def countUnivalSubtrees(self, root):\n"
        "        count = 0\n"
        "        def dfs(node):\n"
        "            nonlocal count\n"
        "            if node is None:\n"
        "                return True\n"
        "            left, right = dfs(node.left), dfs(node.right)\n"
        "            if left and right and (node.left is None or node.left.val == node.val) "
        "and (node.right is None or node.right.val == node.val):\n"
        "                count += 1\n"
        "                return True\n"
        "            return False\n"
        "        dfs(root)\n"
        "        return count\n"
    )
    program = core_judge.build_program("hot200-250", "python", solution)
    sample = entry["samples"][0]
    proc = subprocess.run([sys.executable, "-X", "utf8", "-c", program], input=sample["input"],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    assert native_acm.matches(proc.stdout.strip(), sample["expected"], entry["checker"])


def _client(monkeypatch, tmp_path):
    app = FastAPI()
    app.include_router(practice.router)
    client = TestClient(app)

    async def auth(request):
        return {"username": "tester"}, None

    monkeypatch.setattr(practice, "async_require_user", auth)
    monkeypatch.setattr(practice, "user_db", lambda u: tmp_path / "t.db")
    return client


def test_problem_endpoint_exposes_core_stubs(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    data = client.get("/api/practice/hot100/problem/hot200-186").json()
    assert data["judge_mode"] == "core"
    assert data["codes"]["python"].strip() and data["codes"]["java"].strip()
    hot100 = client.get("/api/practice/hot100/problem/hot100-1").json()
    assert "judge_mode" not in hot100


def test_submit_wraps_core_code_and_accepts(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    entry = native_acm.problem("hot200-186")
    expected = {s["input"]: s["expected"] for s in entry["samples"]}
    seen = {}

    def runner(payload):
        seen["code"] = payload["code"]
        return 200, {"status": "ok", "stdout": expected[payload["stdin"]]}

    monkeypatch.setattr(practice, "_call_runner", runner)
    response = client.post(
        "/api/practice/hot100/submit",
        json={"id": "hot200-186", "language": "python", "code": "class Solution:\n    pass\n", "mode": "core"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["accepted"] is True
    # The runner received a wrapped program, never the raw skeleton.
    assert "run_reference" in seen["code"] and "class Solution" in seen["code"]


def test_submit_acm_mode_passes_code_through(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    entry = native_acm.problem("hot200-186")
    expected = {s["input"]: s["expected"] for s in entry["samples"]}
    seen = {}

    def runner(payload):
        seen["code"] = payload["code"]
        return 200, {"status": "ok", "stdout": expected[payload["stdin"]]}

    monkeypatch.setattr(practice, "_call_runner", runner)
    response = client.post(
        "/api/practice/hot100/submit",
        json={"id": "hot200-186", "language": "python", "code": "correct"},
    )
    assert response.status_code == 200, response.text
    assert seen["code"] == "correct"
