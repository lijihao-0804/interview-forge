"""Account and language behavior of the ACM links on both published dashboards."""
import json
import mimetypes
import os
import shutil
import subprocess
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from fastapi.testclient import TestClient

from interview_forge.api.app import app
from interview_forge.api.routers import practice
from interview_forge.core import default_runtime
from interview_forge.core.problem_catalog import LEETCODE_SLUGS, PROBLEM_BY_ID
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import create_session, create_user, user_db_path
from interview_forge.services import hot200, study

ROOT = Path(__file__).resolve().parents[1]
API = "/api/practice/hot100"
EXTRA = json.loads((ROOT / "data/hot200-extra.json").read_bytes())
BANK_IDS = {"hot100": set(PROBLEM_BY_ID), "hot200": {row["id"] for row in EXTRA}}
# These published lessons extend the original 100 without stdin/stdout fixtures.
LESSON_ONLY = {706, 380, 88, 165, 16, 415, 92, 143, 83, 82, 460, 103, 110, 297, 662, 695, 2035, 232, 179, 221, 470}
ACM_IDS = {"hot100": BANK_IDS["hot100"] - LESSON_ONLY, "hot200": BANK_IDS["hot200"]}


def test_both_dashboards_link_to_their_registered_acm_and_original_problems():
    client = TestClient(app)
    seen = set()
    assert len(BANK_IDS["hot100"]) == 121 and len(BANK_IDS["hot200"]) == 100
    for bank, dashboard in (("hot100", "index.html"), ("hot200", "library/hot200-extra/index.html")):
        markup = (ROOT / dashboard).read_text(encoding="utf-8")
        cards = json.JSONDecoder().raw_decode(markup.split("const problems=", 1)[1].lstrip())[0]
        assert len(cards) == len(BANK_IDS[bank])
        assert {card["id"] for card in cards} == BANK_IDS[bank]
        assert f"const acmBank='{bank}'" in markup
        published = json.JSONDecoder().raw_decode(markup.split("const acmProblemIds=new Set(", 1)[1])[0]
        assert len(published) == 100 and set(published) == ACM_IDS[bank]
        assert '${acmProblemIds.has(problem.id)?`' in markup
        assert 'href="${esc(problem.original)}"' in markup
        assert 'href="/books/ai-exam/acm-playground.html?id=${acmBank}-${problem.id}' in markup
        for card in cards:
            pid = card["id"]
            assert pid not in seen
            seen.add(pid)
            if bank == "hot200":
                assert card["original"] == f"/books/ai-exam/acm-playground.html?id=hot200-{pid}"
            else:
                original = urlsplit(card["original"])
                assert original.hostname == "leetcode.cn" and original.path.rstrip("/") == "/problems/" + LEETCODE_SLUGS[pid]
            key = f"{bank}-{pid}"
            registered = client.get(f"{API}/problem/{key}")
            if bank == "hot100" and pid in LESSON_ONLY:
                assert registered.status_code == 404
                assert (ROOT / card["note"]).is_file()
                continue
            assert registered.status_code == 200 and registered.json()["id"] == key
            assert registered.json()["title"] == card["title"]
            assert (ROOT / registered.json()["solution_url"].lstrip("/")).is_file()
    assert (ROOT / "books/ai-exam/acm-playground.html").is_file()


@pytest.fixture
def accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(server_runtime, "_values", {})
    monkeypatch.setattr(server_runtime, "_provider", lambda: default_runtime)
    monkeypatch.setattr(default_runtime, "_AUTH_READY", False)
    monkeypatch.setattr(default_runtime, "_LAST_SESSION_PURGE", 0)
    monkeypatch.setattr(default_runtime, "AUTH_DB_PATH", tmp_path / "auth.db")
    monkeypatch.setattr(default_runtime, "USERS_DIR", tmp_path / "users")
    clients = []
    for username in ("AcmAlpha", "AcmBeta"):
        account = create_user(username, "test-password-123")
        client = TestClient(app)
        client.cookies.set("forge_session", create_session(int(account["id"])))
        clients.append(client)
    yield clients
    for client in clients:
        client.close()


def test_wa_to_ac_is_per_account_and_problem_across_languages(accounts, monkeypatch):
    alice, bob = accounts
    assert TestClient(app).get(f"{API}/status").status_code == 401
    assert alice.get(f"{API}/status").json() == {"statuses": {}, "username": "AcmAlpha"}
    assert bob.get(f"{API}/status").json() == {"statuses": {}, "username": "AcmBeta"}

    # Stub the external sandbox only. Authentication, judging individual cases,
    # writes, status aggregation and private history all use production code.
    for bank, pid in (("hot100", "1"), ("hot200", "186")):
        key = f"{bank}-{pid}"
        samples = alice.get(f"{API}/problem/{key}").json()["samples"]
        expected = {sample["input"]: sample["expected"] for sample in samples}
        def runner(payload):
            assert payload["language"] in ("java", "python")
            output = expected[payload["stdin"]] if payload["code"] == "correct" else "null"
            return 200, {"status": "ok", "stdout": output}
        monkeypatch.setattr(practice, "_call_runner", runner)
        for lang, code, result, cumulative in (
            ("python", "wrong", False, "attempted"),
            ("java", "correct", True, "accepted"),
            ("python", "wrong", False, "accepted"),
        ):
            response = alice.post(f"{API}/submit", json={"id": key, "language": lang, "code": code})
            assert response.status_code == 200 and response.json()["accepted"] is result
            assert alice.get(f"{API}/status").json()["statuses"][pid] == cumulative
            assert bob.get(f"{API}/status").json()["statuses"] == {}
        history_url = f"{API}/history/{key}"
        records = alice.get(history_url).json()["submissions"]
        assert [(r["language"], r["accepted"]) for r in records] == [
            ("python", False), ("java", True), ("python", False),
        ]
        assert bob.get(history_url).json()["submissions"] == []
        assert bob.get(f"{history_url}/{records[1]['id']}").status_code == 404
    assert alice.get(f"{API}/status").json()["statuses"] == {"1": "accepted", "186": "accepted"}


def test_existing_native_receipts_count_ac_days_per_bank_and_language(accounts):
    alice, bob = accounts
    db = user_db_path("AcmAlpha")
    with closing(server_runtime.connect(db)) as conn, conn:
        for key in ("hot100-1", "hot200-186"):
            # Midnight in China splits the first two receipts. Repeating the same
            # day and the latest WA must preserve two rounds, including on upgrade.
            for stamp, accepted in (("2026-11-12 15:59:59", 1), ("2026-11-12 16:00:00", 1),
                                    ("2026-11-13 08:00:00", 1), ("2026-11-13 08:00:01", 0)):
                conn.execute("INSERT INTO acm_submissions(problem_key,language,code,accepted,submitted_at) "
                             "VALUES(?,'java','',?,?)", (key, accepted, stamp))
        # A provider AC on an already practised day adds an attempt, not a round.
        conn.execute("INSERT INTO submissions(problem_id,status,lang,submitted_at) "
                     "VALUES(1,'ac','Java','2026-11-13T08:00:00+08:00')")
    result = alice.get(f"{API}/status?details=1").json()["progress"]
    for key in ("hot100-1", "hot200-186"):
        assert result[key] == {"rounds": 2, "status": "accepted",
                               "by_language": {"java": {"rounds": 2, "status": "accepted"}}}
    for row in (study.problem_progress(1, db), study.dashboard_data(db)["problems"]["1"],
                hot200.progress(db, 186), hot200.snapshot(db)["dashboard"]["problems"]["186"]):
        assert row["rounds"] == row["by_language"]["java"]["rounds"] == 2
        assert "python" not in row["by_language"]
    assert bob.get(f"{API}/status?details=1").json()["progress"] == {}
    with closing(server_runtime.connect(db)) as conn, conn:
        conn.execute("INSERT INTO acm_submissions(problem_key,language,code,accepted,submitted_at) "
                     "VALUES('hot100-1','python','',1,'2026-11-12 16:01:00'),"
                     "('hot200-186','python','',0,'2026-11-12 16:01:00')")
    result = alice.get(f"{API}/status?details=1").json()["progress"]
    assert result["hot100-1"]["rounds"] == result["hot200-186"]["rounds"] == 2
    assert result["hot100-1"]["by_language"]["python"] == {"rounds": 1, "status": "accepted"}
    assert result["hot200-186"]["by_language"]["python"] == {"rounds": 0, "status": "attempted"}


@pytest.mark.skipif(os.getenv("FORGE_ACM_BROWSER_ACCEPTANCE") != "1", reason="optional Chrome and JDK acceptance")
def test_playground_and_dashboard_follow_real_submissions(accounts, monkeypatch, tmp_path):
    """Browser requests use isolated app sessions; the runner accepts only these two trusted programs."""
    from playwright.sync_api import expect, sync_playwright
    import sys

    from interview_forge.services.core_judge import build_program

    # The supplement editor submits a method. Only its two known, fully
    # wrapped programs are eligible to execute in this isolated test runner.
    wrong = "class Solution:\n    def reverseWords(self, s):\n        s[:] = []"
    java = """import java.util.*;
class Solution {
  public void reverseWords(char[] s) {
    String[] words = new String(s).split(" ");
    Collections.reverse(Arrays.asList(words));
    String.join(" ", words).getChars(0, s.length, s, 0);
  }
}"""
    python_program = build_program("hot200-186", "python", wrong)
    java_program = build_program("hot200-186", "java", java)
    source = tmp_path / "Main.java"
    source.write_text(java_program, encoding="utf-8")
    subprocess.run([shutil.which("javac"), "--release", "17", "-encoding", "UTF-8", str(source)],
                   check=True, timeout=20, capture_output=True)
    commands = {("python", python_program): [sys.executable, "-I", "-c", python_program],
                ("java", java_program): [shutil.which("java"), "-cp", str(tmp_path), "Main"]}

    def trusted_runner(payload):
        result = subprocess.run(commands[payload["language"], payload["code"]], input=payload["stdin"],
                                capture_output=True, text=True, check=True, timeout=15)
        return 200, {"status": "ok", "stdout": result.stdout}

    monkeypatch.setattr(practice, "_call_runner", trusted_runner)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for account_index, client in enumerate(accounts):
            context = browser.new_context(service_workers="block")
            context.add_init_script("localStorage.setItem('learningContentOpenMode','same-tab')")
            def local(route):
                request = route.request
                url = urlsplit(request.url)
                if url.hostname != "localhost":
                    return route.abort()
                if url.path.startswith("/api/") or url.path.endswith(".html"):
                    # The real HTML route injects the account widget used to authorize submissions.
                    response = client.request(request.method, url.path + ("?" + url.query if url.query else ""),
                                              content=request.post_data_buffer, headers={"content-type": "application/json"})
                    return route.fulfill(status=response.status_code, body=response.content,
                                         content_type=response.headers.get("content-type", "application/json"))
                path = (ROOT / unquote(url.path).lstrip("/")).resolve()
                if path.is_dir():
                    path = path / "index.html"
                if not path.is_relative_to(ROOT) or not path.is_file():
                    return route.fulfill(status=404, body="Not found")
                return route.fulfill(path=path, content_type=mimetypes.guess_type(str(path))[0] or "application/octet-stream")
            context.route("**/*", local)
            page = context.new_page()
            page.set_default_timeout(8000)
            for bank, entry, pid in (("hot100", "/index.html", 1), ("hot200", "/library/hot200-extra/index.html", 186)):
                page.goto("http://localhost" + entry)
                page.locator("#showAll").click()
                cards = page.locator(".practice-links")
                expect(cards).to_have_count(len(BANK_IDS[bank]))
                page.locator("#progressLanguage").select_option("")
                ids = cards.locator('a:has-text("本站 ACM")').evaluate_all("(xs) => xs.map(x => x.href)")
                assert len(ids) == len(set(ids)) == 100
                assert {urlsplit(link).query.split("&")[0] for link in ids} == {
                    f"id={bank}-{problem_id}" for problem_id in ACM_IDS[bank]
                }
                badges = cards.locator('[data-acm-problem]').evaluate_all(
                    "(xs) => xs.map(x => Number(x.dataset.acmProblem))")
                assert len(badges) == 100 and set(badges) == ACM_IDS[bank]
                if bank == "hot200":
                    original_hrefs = cards.locator('a:has-text("站内判题")').evaluate_all("(xs) => xs.map(x => x.href)")
                    assert len(original_hrefs) == 100 and all(
                        "acm-playground.html?id=hot200-" in link for link in original_hrefs)
                else:
                    originals = cards.locator('a:has-text("力扣原题")').evaluate_all("(xs) => xs.map(x => x.href)")
                    assert len(originals) == 121 and all(link.startswith("https://leetcode.cn/problems/") for link in originals)
                badge = page.locator(f'[data-acm-problem="{pid}"]')
                expect(badge).to_have_text("ACM 未提交")
                link = badge.locator("..").get_by_text("本站 ACM")
                page.locator("#progressLanguage").select_option("java")
                link.click()
                playground = page
                expect(playground.locator("#language-select")).to_have_value("java")
                chip = playground.locator("#native-progress")
                expect(chip).to_contain_text("未做")
                if bank == "hot100":
                    continue
                expect(playground.locator("#core-note")).to_be_visible()
                page = context.new_page()
                page.goto("http://localhost" + entry)
                badge = page.locator(f'[data-acm-problem="{pid}"]')
                if account_index == 0:
                    for lang, program, status in (("python", wrong, "已尝试"), ("java", java, "已通过"),
                                                   ("python", wrong, "已尝试")):
                        page.locator("#progressLanguage").select_option(lang)
                        playground.locator("#language-select").select_option(lang)
                        playground.locator("#code-editor").fill(program)
                        with playground.expect_response(lambda r: r.url.endswith(API + "/submit")) as submitted:
                            playground.locator("#judge-all-btn").click()
                        assert submitted.value.request.post_data_json == {
                            "id": "hot200-186", "mode": "core", "language": lang, "code": program,
                        }
                        assert submitted.value.ok and submitted.value.json()["accepted"] == (lang == "java")
                        expect(chip).to_contain_text(status)
                        page.evaluate("window.dispatchEvent(new Event('focus'))")
                        expect(badge).to_contain_text(f"ACM {lang.title()} {status}")
            context.close()
        browser.close()
