"""Regression coverage for the generated Hot 100 review checklist."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlsplit

import pytest
from bs4 import BeautifulSoup

from scripts.build.build_html_site import enhance_review_checklist_body

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "books" / "hot100" / "00-总览" / "03-复习清单.html"
MARKDOWN = ROOT / "books" / "hot100" / "00-总览" / "03-复习清单.md"
STORAGE_KEY = "forge.hot100.review-checklist.v1"


def test_generator_turns_task_items_into_controls():
    body = (
        '<ul>\n<li>[ ] <a href="../03-题解/01-哈希表/0001-两数之和.html">'
        '1. 两数之和</a> — 一遍哈希</li>\n</ul>'
    )
    markup = enhance_review_checklist_body(body)
    soup = BeautifulSoup(markup, "html.parser")
    item = soup.select_one("li.review-checklist-item")
    assert item and item["data-review-key"] == "0001-两数之和"
    assert item["data-review-title"] == "1. 两数之和"
    assert "[ ]" not in item.get_text()
    checkbox = item.select_one('label.review-check > input[type="checkbox"]')
    date = item.select_one('label.review-date-field > input[type="date"]')
    add = item.select_one("button[data-review-add-date]")
    history = item.select_one("ul[data-review-date-history]")
    assert checkbox and checkbox["aria-label"] == "1. 两数之和：已复习"
    assert date and date["aria-label"] == "1. 两数之和：选择复习日期"
    assert add and add.has_attr("disabled")
    assert add["aria-label"] == "为「1. 两数之和」添加复习日期"
    assert history and history.has_attr("hidden")
    assert item.select_one(".review-checklist-copy a")["href"].endswith("0001-两数之和.html")


def test_generated_checklist_and_source_copy_are_consistent():
    soup = BeautifulSoup(PAGE.read_text(encoding="utf-8"), "html.parser")
    items = soup.select(".review-checklist .review-checklist-item")
    assert len(items) == 121
    assert len({item["data-review-key"] for item in items}) == len(items)
    assert not soup.select_one("article").get_text().count("[ ]")
    status = soup.select_one(".review-checklist-status[role=status][aria-live=polite]")
    assert status and "取消勾选不会清空日期记录" in status.get_text()
    assert len(soup.select(".review-checklist-copy a")) == len(items)
    for item in items:
        checkbox = item.select_one('label.review-check > input[type="checkbox"][data-review-check]')
        date = item.select_one('label.review-date-field > input[type="date"][data-review-date]')
        add = item.select_one("button[data-review-add-date][disabled]")
        history = item.select_one("ul[data-review-date-history][hidden]")
        assert checkbox and checkbox.get("aria-label", "").endswith("：已复习")
        assert date and date.get("aria-label", "").endswith("：选择复习日期")
        assert add and history
    css = soup.select_one('link[rel="stylesheet"][href*="hot100-review-checklist.css"]')
    script = soup.select_one('script[src*="hot100-review-checklist.js"]')
    assert css and script
    for asset in (css["href"], script["src"]):
        local = (PAGE.parent / urlsplit(asset).path).resolve()
        assert local.is_file() and local.is_relative_to(ROOT)
    copy = MARKDOWN.read_text(encoding="utf-8")
    assert "交互页面可用每题后的日期控件添加、移除多次复习日期" in copy
    assert "直接阅读 Markdown 时，可在行尾手动追加日期" in copy


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        return


@contextmanager
def _local_site():
    handler = partial(_QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as manager:
        try:
            instance = manager.chromium.launch(channel="chrome")
        except pw.Error:
            if not Path(manager.chromium.executable_path).is_file():
                pytest.skip("Install Chromium or Chrome for the browser tests")
            instance = manager.chromium.launch()
        yield instance
        instance.close()


def _chip_dates(page, key):
    return page.locator(f'li[data-review-key="{key}"] .review-date-chip time').all_text_contents()


@pytest.mark.parametrize(
    ("width", "height", "mobile", "color_scheme"),
    [(1280, 900, False, "light"), (390, 844, True, "light"), (320, 700, True, "dark")],
)
def test_checklist_interactions_persist_and_fit_viewport(
    browser, width, height, mobile, color_scheme
):
    with _local_site() as base_url:
        context = browser.new_context(
            viewport={"width": width, "height": height},
            locale="zh-CN",
            is_mobile=mobile,
            has_touch=mobile,
            color_scheme=color_scheme,
            service_workers="block",
        )
        page = context.new_page()
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{base_url}/books/hot100/00-总览/03-复习清单.html", wait_until="domcontentloaded")

        assert page.locator("li.review-checklist-item").count() == 121
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        assert page.evaluate(
            """() => [...document.querySelectorAll(
                '.review-checklist-item input, .review-checklist-item button'
              )].every((control) => {
                const rect = control.getBoundingClientRect();
                return rect.width === 0 || (rect.left >= -1 && rect.right <= innerWidth + 1);
              })"""
        )
        assert page.evaluate(
            """() => [...document.querySelectorAll('.review-checklist-item')].every((item) => {
                const bounds = (selector) => item.querySelector(selector).getBoundingClientRect();
                const check = bounds('.review-check');
                const copy = bounds('.review-checklist-copy');
                const date = bounds('.review-date-controls');
                const separated = (a, b) => a.right <= b.left + 1 || b.right <= a.left + 1
                  || a.bottom <= b.top + 1 || b.bottom <= a.top + 1;
                const hitTargetOk = innerWidth > 720 || (check.width >= 44 && check.height >= 44);
                return hitTargetOk && separated(check, copy) && separated(check, date)
                  && separated(copy, date);
              })"""
        )
        if color_scheme == "dark":
            assert page.evaluate("matchMedia('(prefers-color-scheme: dark)').matches")
            assert page.locator(".review-checklist-item").first.evaluate(
                "el => getComputedStyle(el).backgroundColor !== 'rgb(255, 255, 255)'"
            )

        checkbox = page.get_by_role("checkbox", name="1. 两数之和：已复习", exact=True)
        date = page.get_by_label("1. 两数之和：选择复习日期", exact=True)
        add = page.get_by_role("button", name="为「1. 两数之和」添加复习日期", exact=True)
        late_checkbox = page.get_by_role("checkbox", name="283. 移动零：已复习", exact=True)
        late_date = page.get_by_label("283. 移动零：选择复习日期", exact=True)
        late_add = page.get_by_role("button", name="为「283. 移动零」添加复习日期", exact=True)
        first_item = page.locator('li[data-review-key="0001-两数之和"]')
        late_item = page.locator('li[data-review-key="0283-移动零"]')

        assert add.is_disabled() and late_add.is_disabled()
        checkbox.focus()
        page.keyboard.press("Space")
        late_checkbox.focus()
        page.keyboard.press("Space")
        assert checkbox.is_checked() and late_checkbox.is_checked()
        assert first_item.locator(".review-date-history").is_hidden()
        assert late_item.locator(".review-date-history").is_hidden()

        date.fill("2026-08-25")
        assert add.is_enabled()
        add.click()
        date.fill("2026-09-25")
        add.click()
        assert _chip_dates(page, "0001-两数之和") == ["2026-08-25", "2026-09-25"]

        late_date.fill("2026-09-01")
        late_add.click()
        assert _chip_dates(page, "0283-移动零") == ["2026-09-01"]
        assert not errors

        stored = json.loads(page.evaluate("key => localStorage.getItem(key)", STORAGE_KEY))
        assert stored["0001-两数之和"] == {
            "checked": True,
            "dates": ["2026-08-25", "2026-09-25"],
        }
        assert stored["0283-移动零"] == {"checked": True, "dates": ["2026-09-01"]}

        page.reload(wait_until="domcontentloaded")
        assert page.get_by_role("checkbox", name="1. 两数之和：已复习", exact=True).is_checked()
        assert page.get_by_role("checkbox", name="283. 移动零：已复习", exact=True).is_checked()
        assert _chip_dates(page, "0001-两数之和") == ["2026-08-25", "2026-09-25"]
        assert _chip_dates(page, "0283-移动零") == ["2026-09-01"]

        page.get_by_role(
            "button", name="移除「1. 两数之和」的复习日期 2026-08-25", exact=True
        ).click()
        assert _chip_dates(page, "0001-两数之和") == ["2026-09-25"]
        page.reload(wait_until="domcontentloaded")
        assert _chip_dates(page, "0001-两数之和") == ["2026-09-25"]

        checkbox = page.get_by_role("checkbox", name="1. 两数之和：已复习", exact=True)
        checkbox.focus()
        page.keyboard.press("Space")
        page.reload(wait_until="domcontentloaded")
        assert not page.get_by_role("checkbox", name="1. 两数之和：已复习", exact=True).is_checked()
        assert _chip_dates(page, "0001-两数之和") == ["2026-09-25"]

        page.get_by_role(
            "button", name="移除「1. 两数之和」的复习日期 2026-09-25", exact=True
        ).click()
        page.reload(wait_until="domcontentloaded")
        assert page.locator('li[data-review-key="0001-两数之和"] .review-date-history').is_hidden()
        stored = json.loads(page.evaluate("key => localStorage.getItem(key)", STORAGE_KEY))
        assert "0001-两数之和" not in stored
        assert stored["0283-移动零"] == {"checked": True, "dates": ["2026-09-01"]}
        assert not errors
        context.close()
