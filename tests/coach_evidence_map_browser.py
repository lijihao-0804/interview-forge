"""Offline Chrome check with the real materials dialog styles and synthetic cards only."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ASSETS = Path(__file__).resolve().parents[1] / "assets"
ROWS = [
    {"kind": "pdf", "text": "负责批次去重，耗时下降 30%。", "owner": "本人", "project": "仓储盘点"},
    {"kind": "code", "text": "实现批次去重", "raw": "def dedupBatch(event):", "owner": "待确认"},
    {"kind": "test", "text": "验证批次去重，耗时下降 45%。", "raw": "assert dedupBatch(event)"},
    {"kind": "manual", "text": "项目名称：仓储盘点", "owner": "团队"},
    {"kind": "doc", "text": "重试策略"},
    {"kind": "document", "text": "核对盘点流程。", "title": "合成文档名"},
    {"kind": "code", "raw": "throw new Error('inert');"},
    {"kind": "test", "text": "验证重试策略"},
]


def exercise(browser, width, out):
    context = browser.new_context(viewport={"width": width, "height": 844}, offline=True)
    page = context.new_page()
    page.set_default_timeout(4000)
    errors, requests = [], []
    page.on("pageerror", lambda err: errors.append(type(err).__name__))
    page.on("request", lambda req: requests.append(req.resource_type))
    page.set_content("""<html lang="zh-CN"><meta charset="utf-8">
        <dialog id="materialsPanel">
          <header><h2>简历与项目面试</h2><button class="button">清空资料</button><button class="button">关闭</button></header>
          <div id="materialsScroll"><section id="materialsReview">
            <h3>这次从哪条经历问起？</h3><div id="map"></div>
            <article><strong>S1</strong><p>负责批次去重，耗时下降 30%。</p></article>
          </section></div>
        </dialog></html>""")
    for css in ("ai-assistant.css", "coach-materials.css", "coach-evidence-map.css"):
        page.add_style_tag(path=ASSETS / css)
    page.add_script_tag(path=ASSETS / "coach-evidence-map.js")
    page.evaluate("""rows => {
        window.calls = [];
        const host = document.querySelector("#map");
        window.draw = (items, review = true) => ForgeEvidenceMap.render(host,items,{
          focus: i => calls.push(["focus",i]),
          prioritize: review ? i => calls.push(["prioritize",i]) : undefined
        });
        window.fits = () => [document.querySelector('#materialsScroll'),host,
            ...host.querySelectorAll('button')].every(n => n.scrollWidth <= n.clientWidth+1);
        window.rows = rows;
        materialsPanel.showModal();
        draw(rows);
    }""", ROWS)
    view = page.locator(".forge-evidence-map")
    expect(view.locator(".em-node")).to_have_count(8)
    expect(view.locator(".em-link").first).to_contain_text("30% / 45%")
    expect(view.locator(".em-prioritize")).to_have_count(0)
    assert page.evaluate("fits()")
    height = view.bounding_box()["height"]
    assert height < 360, height
    page.screenshot(path=out / f"map-{width}.png")
    view.locator(".em-expand").click()
    expect(view.locator(".em-link")).to_have_count(3)
    view.locator(".em-link").first.click()
    expect(view.locator(".em-node").nth(2)).to_be_focused()
    expect(view.locator(".em-link").first).to_contain_text("45% / 30%")
    view.locator(".em-focus").click()
    view.locator(".em-prioritize").click()
    assert page.evaluate("calls") == [["focus", 2], ["prioritize", 2]]
    page.evaluate("draw(rows,false)")
    view.locator(".em-node").nth(1).press("Enter")
    expect(view.locator(".em-node").nth(1)).to_have_attribute("aria-pressed", "true")
    expect(view.locator(".em-prioritize")).to_have_count(0)
    view.locator(".em-focus").click()
    assert page.evaluate("calls.at(-1)") == ["focus", 1]
    page.evaluate("document.documentElement.dataset.theme='dark'")
    assert page.evaluate("fits()")
    page.screenshot(path=out / f"lookup-{width}.png")
    assert all(s not in view.inner_html() for s in ("dedupBatch", "合成文档名", "inert"))
    page.evaluate("""() => {
        window.stale = document.querySelector('.em-focus');
        draw([{kind:'manual', text:'<img src=x onerror=alert(1)>'}]);
        stale.click();
    }""")
    expect(view.locator("img,script,a")).to_have_count(0)
    expect(view).to_contain_text("再选一条")
    page.evaluate("draw([])")
    expect(view).to_have_count(0)
    assert page.evaluate("calls.length") == 3 and not errors and not requests
    print(f"Chrome {width}: {height:.0f}px, focus, priority, read-only, keyboard, cleanup and offline passed")
    context.close()


if __name__ == "__main__":
    output = Path(os.environ.get("IF_EVIDENCE_SHOTS", "output/playwright/coach-evidence-map"))
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(
            channel="chrome", headless=True,
            args=["--disable-background-networking", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND"],
        )
        try:
            for size in (1280, 390):
                exercise(chrome, size, output)
        finally:
            chrome.close()
