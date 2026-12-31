"""Regressions for P1 #09 (private Q&A favorite links) and #10 (progress scope)."""
from contextlib import closing
import json
import sqlite3
from pathlib import Path

from interview_forge.services.favorites import add_favorite, list_favorites
from scripts.build.build_html_site import SolutionCollectionPage, transform_solution_page

ROOT = Path(__file__).resolve().parents[1]


def _insert_legacy_favorite(db_path, target_type, target_id, module_id, title, url):
    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute(
            "INSERT INTO favorites(target_type, target_id, module_id, module_title, title, url, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (target_type, target_id, module_id, "面试知识库", title, url, "2026-12-29T10:00:00+08:00"),
        )
        connection.commit()


def test_legacy_private_qa_favorite_url_is_repaired_from_current_manifest(tmp_path, monkeypatch):
    qa = tmp_path / "qa"
    qa.mkdir()
    manifest = {
        "R48": {"f": "chapter-01.html", "a": "r48"},
        "A08": {"f": "chapter-01.html", "a": "a08"},
        "AD01": {"f": "chapter-14.html", "a": "ad01"},
        "BAD": {"f": "../escape.html", "a": "bad"},
    }
    (qa / "qa-index.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setenv("INTERVIEW_FORGE_INTERVIEW_QA_DIR", str(qa))
    db = tmp_path / "learner.db"

    # Initialize the schema, then seed rows exactly as a stale client would have written them.
    add_favorite(
        "content", "hot100:0001", module_id="hot100", title="两数之和",
        url="/books/hot100/03-题解/Array/0001-两数之和.html", db_path=db,
    )
    legacy_url = "/library/interview-qa-study/chapter-01.html#a08"
    bad_url = "/library/interview-qa-study/chapter-01.html#keep"
    _insert_legacy_favorite(db, "content", "interview-qa-study:R48", "interview-qa-study", "R48 · Agent 记忆冲突", legacy_url)
    _insert_legacy_favorite(db, "content", "interview-qa-study:A08", "interview-qa-study", "A08", legacy_url)
    _insert_legacy_favorite(db, "content", "interview-qa-study:BAD", "interview-qa-study", "BAD", bad_url)
    # Older rows may predate the redundant module_id column.
    _insert_legacy_favorite(db, "content", "interview-qa-study:AD01", "", "AD01", legacy_url)

    items = {item["target_id"]: item for item in list_favorites(db_path=db)}
    assert items["interview-qa-study:R48"]["url"] == "/library/interview-qa-study/chapter-01.html#r48"
    assert items["interview-qa-study:A08"]["url"] == "/library/interview-qa-study/chapter-01.html#a08"
    assert items["interview-qa-study:AD01"]["url"] == "/library/interview-qa-study/chapter-14.html#ad01"
    assert items["interview-qa-study:BAD"]["url"] == bad_url
    assert items["hot100:0001"]["url"] == "/books/hot100/03-题解/Array/0001-两数之和.html"

    # Listing only repairs the response; persisted rows remain untouched until rewritten.
    with closing(sqlite3.connect(db)) as connection:
        stored = connection.execute(
            "SELECT url FROM favorites WHERE target_id='interview-qa-study:R48'"
        ).fetchone()[0]
    assert stored == legacy_url

    add_favorite(
        "content", "interview-qa-study:R48", module_id="interview-qa-study", title="R48 · Agent 记忆冲突",
        url=legacy_url, db_path=db,
    )
    with closing(sqlite3.connect(db)) as connection:
        stored = connection.execute(
            "SELECT url FROM favorites WHERE target_id='interview-qa-study:R48'"
        ).fetchone()[0]
    assert stored == "/library/interview-qa-study/chapter-01.html#r48"


def test_private_qa_favorite_url_is_preserved_without_a_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("INTERVIEW_FORGE_INTERVIEW_QA_DIR", "")
    db = tmp_path / "learner.db"
    legacy_url = "/library/interview-qa-study/chapter-01.html#a08"
    add_favorite(
        "content", "interview-qa-study:R48", module_id="interview-qa-study", title="R48 · Agent 记忆冲突",
        url=legacy_url, db_path=db,
    )
    assert list_favorites(db_path=db)[0]["url"] == legacy_url


def test_company_solution_pages_use_independent_company_progress():
    page_704 = (ROOT / "books/company-solutions/Array/0704-二分查找.html").read_text(encoding="utf-8")
    assert "704. 二分查找" in page_704
    assert 'id="solutionProgress"' in page_704
    assert 'data-module-id="company-solutions"' in page_704
    assert 'data-content-id="company-solutions:0704"' in page_704
    assert "solution-progress.js" in page_704
    for page in (ROOT / "books/company-solutions").rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if 'id="solutionProgress"' in text:
            assert 'data-module-id="company-solutions"' in text, page

    hot100 = (ROOT / "books/hot100/03-题解/17-技巧/0287-寻找重复数.html").read_text(encoding="utf-8")
    assert 'id="solutionProgress"' in hot100
    assert "solution-progress.js" in hot100


def test_solution_progress_transform_applies_independent_module_for_company_solutions():
    base = (
        '<!doctype html><html><head><title>x</title></head><body>'
        '<div class="site-shell"><main class="reader-card"><article class="markdown-body">'
        '<h1>704. 二分查找</h1><p>body</p></article></main></div></body></html>'
    )
    css, js = "a/solution-progress.css", "a/solution-progress.js"

    company = transform_solution_page(
        base, Path("books/company-solutions/Array/0704-二分查找.md"), "", css, js,
    )
    assert 'id="solutionProgress"' in company
    assert 'data-module-id="company-solutions"' in company
    assert 'data-content-id="company-solutions:0704"' in company
    assert "solution-progress.css" in company and "solution-progress.js" in company
    assert 'id="selftestBar"' in company

    hot100 = transform_solution_page(
        base, Path("books/hot100/03-题解/Array/0704-二分查找.md"), "", css, js,
    )
    assert 'id="solutionProgress"' in hot100
    assert "solution-progress.css" in hot100 and "solution-progress.js" in hot100

    collection = SolutionCollectionPage(
        "hot200-extra", "Hot 200 面板", "Array", 704, "hot200-extra:0704", "java,python", [], "demo.html",
    )
    collection_page = transform_solution_page(
        base, Path("books/company-solutions/Array/0704-二分查找.md"), "", css, js, collection,
    )
    assert 'id="solutionProgress"' in collection_page
    assert 'data-module-id="hot200-extra"' in collection_page
    assert 'data-content-id="hot200-extra:0704"' in collection_page
    assert "solution-progress.css" in collection_page and "solution-progress.js" in collection_page
