"""Public exercise release and private-reader separation."""
import json
import sqlite3
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from interview_forge.api.app import app
from interview_forge.core.problem_catalog import PROBLEMS
from scripts.build.build_handwriting import MODULE, dashboard, load
from tests import test_private_archive as fixtures

ROOT = Path(__file__).resolve().parents[1]


def test_handwriting_reuses_hot100_catalog_without_leetcode_actions():
    items = load(ROOT / "books" / MODULE / "source")
    html = (ROOT / "library" / MODULE / "index.html").read_text("utf8")
    assert html == dashboard(items)
    soup = BeautifulSoup(html, "html.parser")
    assert soup.select_one('body[data-forge-page="catalog"] .shell > .masthead')
    assert soup.select_one('.hero .example[href="chapter-9001.html"]')
    assert soup.select_one('link[href^="../../assets/workspace-layout.css"]')
    assert soup.select_one("#problemGrid .catalog-toolbar #compactView")
    assert soup.select_one("#problemGrid #grid.grid")
    for name in ("search", "category", "difficulty", "track", "tier", "status", "sortOrder"):
        assert soup.select_one(f'label[for="{name}"]')
        assert soup.find(id=name)
    assert not soup.select_one("#leetcodeSyncBtn, #leetcodeSyncModal")
    assert "/api/leetcode" not in html
    questions = json.loads(soup.select_one("#questions").string)
    assert [q["number"] for q in questions] == [q["number"] for q in items]
    assert all(q["method"] and q["filename"] and "answer" not in q for q in questions)


def test_scope_and_catalog_are_in_sync():
    manifest = json.loads((ROOT / "library/manifest.json").read_text("utf8"))
    index = json.loads((ROOT / "library/search-index.json").read_text("utf8"))
    modules = {m["id"]: m for m in manifest["modules"]}
    assert "interview-qa-study" not in modules
    assert not any(q["module_id"] == "interview-qa-study" for q in index)
    expected = [f"hot100:{p['id']:04d}" for p in PROBLEMS]
    assert [c["id"] for c in modules["hot100"]["chapters"]] == expected
    assert [c["id"] for c in index if c["module_id"] == "hot100"] == expected
    items = load(ROOT / "books" / MODULE / "source")
    assert {p["number"] for p in items} == set(range(9001, 9037))
    assert [p["priority"] for p in items] == sorted(p["priority"] for p in items)
    assert len(items) == modules[MODULE]["chapter_count"]
    assert [c["id"] for c in index if c["module_id"] == MODULE] == [c["id"] for c in modules[MODULE]["chapters"]]
    for p, chapter in zip(items, modules[MODULE]["chapters"]):
        url = chapter["url"]
        assert manifest["routes"]["/library/" + url] == {
            "module_id": MODULE, "content_id": f"{MODULE}:{p['number']}"
        }
        soup = BeautifulSoup((ROOT / "library" / url).read_text("utf8"), "html.parser")
        assert soup.body["data-problem"] == str(p["number"])
        assert soup.select_one(".site-shell-cols .sol-rail-left .sol-nav-item.current")["href"] == p["filename"]
        assert soup.select_one(".sol-rail-right a[href='#question-title']")
        assert soup.select_one("main.reader-card .hot100-solution #selftestToggle")
        assert soup.select_one("#solutionProgress")["data-content-id"] == chapter["id"]
        assert not soup.select_one('script[src*="/solution-progress.js"]')
        assert soup.select_one("#editor #code") and soup.select_one("#notes textarea")
        assert soup.select_one(".chapter-nav #prev") and soup.select_one(".chapter-nav #next")
        assert not soup.select_one("#answer .legacy-solution-panel .language-panel")
        assert soup.select_one("#examples").text == p["examples"]
        assert soup.select_one("#code").text == p["initial"]
        assert soup.select_one("#question").get_text(strip=True)
        assert soup.select_one("#answer .codehilite")
        if p["lang"] == "python":
            compile(p["initial"] + "\n" + p["examples"], url, "exec")
        else:
            with sqlite3.connect(":memory:") as db:
                db.executescript(p["schema"])
                query = soup.select_one("code.language-sql").text.split(";\n\n", 1)[1]
                assert str(db.execute(query).fetchall()) == p["examples"]


def test_old_bookmarks_redirect_without_exposing_personal_progress():
    with TestClient(app) as client:
        for p in load(ROOT / "books" / MODULE / "source"):
            if "legacy" not in p:
                continue
            old = f"/books/hot100/03-题解/{p['legacy']}/{p['number']}-{p['title']}.html"
            r = client.get(old, follow_redirects=False)
            assert r.status_code == 308
            assert r.headers["location"] == "/library/ai-handwriting/" + p["filename"]


def test_new_private_chapters_require_the_owner():
    case = fixtures.PrivateArchiveTests()
    try:
        case.setUp()
        site = case.root / "qa"
        site.mkdir()
        with patch.dict("os.environ", {"INTERVIEW_FORGE_INTERVIEW_QA_DIR": str(site)}):
            for name in ("chapter-18.html", "qa-index.json", "mock.html"):
                (site / name).write_text("PRIVATE_QA_FIXTURE", encoding="utf8")
                path = "/library/interview-qa-study/" + name
                for who, expected in [(None, 401), ("reader-token", 403), ("admin-token", 403), ("owner-token", 200)]:
                    response = case.request(path, who)
                    assert response.status_code == expected
                    assert ("PRIVATE_QA_FIXTURE" in response.text) == (expected == 200)
    finally:
        case.doCleanups()
