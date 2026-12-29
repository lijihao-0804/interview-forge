"""Offline browser verification for P2 #17-#21 (modals, bookshelf search, full-text search, highlight contrast)."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from interview_forge.api.routers.static import _inject_html

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://p2-search.test"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as manager:
        try:
            instance = manager.chromium.launch(channel="chrome")
        except pw.Error:
            instance = manager.chromium.launch()
        yield instance
        instance.close()


def _site(browser, width: int = 1280, color_scheme: str = "dark"):
    context = browser.new_context(
        viewport={"width": width, "height": 864},
        color_scheme=color_scheme,
        service_workers="block",
        has_touch=width <= 400,
    )
    errors: list[str] = []

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname != "p2-search.test":
            return route.abort()
        path = unquote(url.path)
        if path == "/library/search-index.json":
            entries = [
                {
                    "module_id": "rag",
                    "module_title": "RAG 实战",
                    "kind": "chapter",
                    "title": f"Python 章节 {i}",
                    "url": f"rag/chapter-{i:02d}.html",
                    "text": f'<meta charset="utf-8"><span>Python</span> 详细说明 第 {i} 篇',
                }
                for i in range(1, 75)
            ]
            return route.fulfill(json=entries)
        if path == "/api/search":
            return route.fulfill(status=503, json={"error": "offline"})
        if path.startswith("/api/"):
            return route.fulfill(status=401, json={})
        target = (ROOT / path.lstrip("/")).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_relative_to(ROOT) or not target.is_file():
            return route.fulfill(status=404, body="")
        if target.suffix == ".html":
            return route.fulfill(content_type="text/html; charset=utf-8", body=_inject_html(path, target.read_bytes()))
        return route.fulfill(path=target)

    context.route("**/*", respond)
    page = context.new_page()
    page.set_default_timeout(6000)
    page.on("pageerror", lambda err: errors.append(str(err)))
    return context, page, errors


def test_bookshelf_search_pagination_and_clean_snippets(browser):
    context, page, errors = _site(browser, 1280)
    try:
        page.goto(SITE + "/library/index.html", wait_until="domcontentloaded")
        page.locator("#shelfSearch").fill("Python")
        pw.expect(page.locator("#chapterHits .hit-item")).to_have_count(30)
        text = page.locator("#chapterHits").inner_text()
        assert "<meta" not in text and "<span" not in text
        more = page.locator("#chapterHits .hit-more-btn")
        pw.expect(more).to_be_visible()
        more.click()
        pw.expect(page.locator("#chapterHits .hit-item")).to_have_count(60)
        assert not errors
    finally:
        context.close()


def test_fulltext_search_pagination_single_status_and_card_click(browser):
    context, page, errors = _site(browser, 400)
    try:
        page.goto(SITE + "/library/search.html", wait_until="domcontentloaded")
        page.locator("#searchInput").fill("Python")
        pw.expect(page.locator("#results .chapter-card")).to_have_count(60)
        pw.expect(page.locator("#searchLoadMore")).to_be_visible()
        page.locator("#searchLoadMore").click()
        pw.expect(page.locator("#results .chapter-card")).to_have_count(74)
        page.locator("#searchInput").fill("不可能存在的关键词xyz")
        pw.expect(page.locator("#searchSummary")).to_contain_text("没有找到")
        # Single status message: #results must NOT repeat a second .empty notice.
        assert page.locator("#results .empty").count() == 0
        assert not errors
    finally:
        context.close()


def test_search_target_highlight_high_contrast_in_dark_theme(browser):
    context, page, errors = _site(browser, 400, color_scheme="dark")
    try:
        page.goto(SITE + "/library/rag/chapter-01.html?q=RAG", wait_until="domcontentloaded")
        hit = page.locator("mark.search-target-hit").first
        pw.expect(hit).to_be_visible()
        color = hit.evaluate("el => getComputedStyle(el).color")
        assert color == "rgb(27, 34, 52)", color
        assert not errors
    finally:
        context.close()
