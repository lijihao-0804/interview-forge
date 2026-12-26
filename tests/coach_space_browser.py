"""Chrome checks for the personal library. No model, real login or external endpoint.

python -m tests.coach_space_browser
python -m tests.coach_space_browser --site  # same flow, disposable local SQLite site
"""

import argparse
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/github-space/space-frontend"
ORIGIN = "http://127.0.0.1:49123"
NOTE = "回访采用分组抽样。"
NAME = "项目 + 回访 25%.md"
LONG_NAME = "验证记录" + "A" * 38 + "修订稿.txt"

# The default harness needs only the frontend. The injected API has no network
# access. In particular, an original is never an input to the search mock.
HARNESS = r"""
const scope = "synthetic-scope", uuid = () => crypto.randomUUID();
const originals = new Map(), texts = new Map();
window.operations = [];
const api = async (path, options = {}) => {
  if (path === "/api/chat/materials") return {scope};
  const raw = options.body instanceof File;
  const body = raw ? {op:"upload"} : JSON.parse(options.body || "{}");
  const {op,id,revision} = body;
  operations.push([path,op || "list"]);
  const check = ok => { if (!ok) { window.fixtureError = true; throw Error("contract"); } };
  if (op && !raw) check(body.scope === scope);
  if (path === "/api/chat/space") {
    if (raw) {
      const h = options.headers, file = options.body, previous = h["X-Space-Id"];
      check(h["Content-Type"] === "application/octet-stream" && h["X-Space-Consent"] === "1" &&
            h["X-Space-Scope"] === scope && h["X-Space-Name"] === encodeURIComponent(file.name));
      check(previous ? originals.get(previous).revision === h["X-Space-Revision"] : !h["X-Space-Revision"]);
      const key = previous || uuid();
      originals.set(key, {id:key, revision:uuid(), name:file.name, kind:file.name.split(".").pop(),
        size_bytes:file.size, created_at:new Date().toISOString(), file});
    } else if (op) {
      const row = originals.get(id);
      check(row.revision === revision);
      if (op === "download") {
        check(options.returnBlob === true);
        return new Blob([row.file], {type:"application/octet-stream"});
      }
      check(op === "drop");
      originals.delete(id);
    }
    const files = [...originals.values()].map(({file,...item}) => item);
    const sum = rows => [...rows].reduce((n,r) => n + r.size_bytes, 0);
    const file_bytes = sum(files), text_bytes = sum(texts.values());
    return {scope,files,quota:{file_bytes,text_bytes,used_bytes:file_bytes+text_bytes,limit_bytes:100*1024**2}};
  }
  check(path === "/api/chat/documents");
  let saved, hits;
  if (op === "save") {
    const text = body.pages[0].text;
    check(body.consent && text === "回访采用分组抽样。");
    saved = uuid();
    texts.set(saved, {id:saved,revision:uuid(),version:1,pages:1,enabled:false,title:body.title,
      kind:body.kind,size_bytes:new Blob([text]).size,text});
  } else if (op === "search") {
    hits = body.allow.map(ref => {
      const row = texts.get(ref.id);
      check(row.enabled && row.revision === ref.revision && row.text.includes(body.query));
      return {...ref,page:1,start:1,end:1,text:row.text};
    });
  } else if (op) {
    const row = texts.get(id);
    check(row.revision === revision);
    if (op === "drop") texts.delete(id);
    else { check(op === "grant" && body.consent); row.enabled = true; row.revision = uuid(); }
  }
  return {scope,saved,hits,documents:[...texts.values()].map(({text,...d}) => d)};
};
ForgeMaterials.mount({api, context:() => "local", ready:() => true, error:() => {window.fixtureError=true}});
"""


def offline(browser, out, width):
    page_html = (ROOT / "pages/ai-assistant.html").read_text(encoding="utf-8")
    start = page_html.index('<dialog id="materialsPanel"')
    dialog = page_html[start : page_html.index("</dialog>", start) + len("</dialog>")]
    styles = ("ai-assistant", "coach-materials", "coach-documents")
    scripts = (
        "coach-pdf",
        "coach-scan",
        "coach-projects",
        "coach-documents",
        "coach-materials",
    )
    html = (
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        + "".join(f'<link rel="stylesheet" href="/assets/{n}.css">' for n in styles)
        + '<body><button id="materialsOpen">项目资料</button><button id="materialsMenu"></button>'
        + '<details id="coachCommands"></details>'
        + dialog
        + "".join(f'<script src="/assets/{n}.js"></script>' for n in scripts)
        + f"<script>{HARNESS}</script></body></html>"
    )
    allowed = {f"{n}.css" for n in styles} | {f"{n}.js" for n in scripts}
    allowed.update(("vendor/pdfjs/pdf.min.js", "vendor/pdfjs/pdf.worker.min.js"))
    errors = []

    def serve(route):
        url = route.request.url
        if url == ORIGIN + "/":
            return route.fulfill(body=html, content_type="text/html; charset=utf-8")
        name = urlsplit(url).path.removeprefix("/assets/")
        if url.startswith(ORIGIN + "/assets/") and name in allowed:
            mime = "text/css" if name.endswith(".css") else "application/javascript"
            return route.fulfill(path=ROOT / "assets" / name, content_type=mime)
        errors.append("unexpected network request")
        return route.abort()

    ctx = browser.new_context(
        viewport={"width": width, "height": 840},
        locale="zh-CN",
        service_workers="block",
        is_mobile=width < 500,
        has_touch=width < 500,
    )
    try:
        ctx.route("**/*", serve)
        page = ctx.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(e.name))
        page.goto(ORIGIN + "/")
        page.click("#materialsOpen")
        workflow(
            page,
            out,
            width,
            None,
            [],
            [],
            lambda n: page.screenshot(path=out / f"{n}-{width}.png"),
        )
        assert not errors and not page.evaluate("!!window.fixtureError"), errors
        assert page.evaluate("operations.filter(x=>x[1]==='upload').length") == 4
    finally:
        ctx.close()


def workflow(page, out, width, info, stream, voices, shot):
    assert not info
    box = page.locator("#projectLibrary")
    status = page.locator("#materialsStatus")
    panel = page.locator("#materialsPanel")
    panel.locator("[data-tab=library]").click()

    def button(name, root=box):
        return root.get_by_role("button", name=name, exact=True)

    def named(name):
        return box.locator(".cd-file").filter(has_text=name)

    def capture(name):
        assert page.evaluate("""() => {
          const panel = document.querySelector("#materialsPanel");
          const scroll = document.querySelector("#materialsScroll");
          const r = scroll.getBoundingClientRect();
          return panel.scrollWidth <= panel.clientWidth + 1 && scroll.scrollWidth <= scroll.clientWidth + 1 &&
            r.left >= 0 && r.right <= innerWidth && [...projectLibrary.querySelectorAll("button")].every(b => {
              if (!b.getClientRects().length) return true;
              const q = b.getBoundingClientRect();
              return q.left >= r.left - 1 && q.right <= r.right + 1;
            });
        }"""), (name, width)
        shot(name)

    def upload(name, content, old=None):
        picker = (named(old) if old else box).get_by_label(
            "选择替换原件" if old else "选择原件", exact=True
        )
        picker.set_input_files(
            {"name": name, "mimeType": "application/octet-stream", "buffer": content}
        )
        confirm = button("确认替换" if old else "确认上传")
        expect(confirm).to_be_disabled()
        box.get_by_label("同意保存原件").check()
        if old:
            expect(box).to_contain_text("搜索授权不会改变")
            capture("replace")
        confirm.click()
        expect(named(name)).to_be_visible()

    expect(box).to_contain_text("已用 0 B / 100 MiB")
    button("文件原件").click()
    expect(box).to_contain_text("不会被搜索")
    upload(NAME, NOTE.encode())
    with page.expect_download() as received:
        button("下载", named(NAME)).click()
    assert received.value.suggested_filename == NAME
    assert received.value.path().read_bytes() == NOTE.encode()
    button("导入文本", named(NAME)).click()
    expect(box.get_by_label("待保存文字")).to_have_value(NOTE)
    box.get_by_label("文档标题").fill("回访纪要")
    expect(button("确认保存")).to_be_disabled()
    box.get_by_label("同意保存文字").check()
    button("确认保存").click()
    doc = box.locator(".cd-item").filter(has_text="回访纪要")
    expect(doc).to_contain_text("未授权")
    expect(doc).to_contain_text(f"{len(NOTE.encode())} B")
    expect(box).to_contain_text(f"已用 {2 * len(NOTE.encode())} B")
    button("授权搜索", doc).click()
    box.get_by_label("同意授权搜索").check()
    button("确认授权").click()
    box.get_by_label("搜索范围 · 回访纪要").check()
    box.get_by_label("查找关键词").fill("抽样")
    button("查找片段").click()
    button("加入本次资料").click()
    expect(panel.locator("#materialsActions")).to_contain_text("核对所选 · 1")
    capture("texts")
    button("文件原件").click()
    sheet = page.context.new_page()
    try:
        sheet.set_content("<p>Delivery report</p>")
        pdf = sheet.pdf()
    finally:
        sheet.close()
    upload("交付清单.pdf", pdf)
    upload(LONG_NAME, b"a" * (5 * 1024**2 + 1))
    expect(named(LONG_NAME)).to_contain_text("> 5 MiB")
    expect(button("导入文本", named(LONG_NAME))).to_be_disabled()
    expect(button("下载", named(LONG_NAME))).to_be_enabled()
    capture("files")
    box.get_by_label("筛选原件名称").fill("交付")
    expect(box.locator(".cd-file")).to_have_count(1)
    box.get_by_label("原件格式").select_option("md")
    expect(box).to_contain_text("没有匹配")
    box.get_by_label("原件格式").select_option("pdf")
    button("导入文本", named("交付清单.pdf")).click()
    expect(box.get_by_label("待保存文字")).to_have_value("Delivery report")
    box.locator("summary").click()
    expect(box.locator(".pm-scan")).to_be_visible()
    capture("pdf")
    button("取消").click()
    upload("另存.txt", b"updated", NAME)
    expect(named(NAME)).to_have_count(0)
    for name in ("另存.txt", LONG_NAME, "交付清单.pdf"):
        button("删除", named(name)).click()
        button("确认删除").click()
        expect(status).to_contain_text("已删除原件")
    expect(box).to_contain_text(f"已用 {len(NOTE.encode())} B")
    button("文本库").click()
    expect(doc).to_contain_text("已授权")
    expect(panel.locator("#materialsActions")).to_contain_text("核对所选 · 1")
    button("删除", doc).click()
    button("确认删除").click()
    expect(box).to_contain_text("已用 0 B")
    expect(panel.locator("#materialsActions")).to_contain_text("核对所选 · 0")
    assert page.evaluate(
        "!JSON.stringify([sessionStorage,localStorage]).includes('回访')"
    )
    page.click("#materialsClose")
    expect(panel).not_to_be_visible()
    assert not panel.text_content().count("回访纪要")
    if urlsplit(page.url).path == "/pages/ai-assistant.html":
        # The response is already complete when the synthetic login expires.
        # A check performed only before POST would leak a download here.
        assert urlsplit(page.url).hostname == "127.0.0.1"
        page.click("#coachCommands summary")
        page.click("#materialsSpace")
        expect(panel.locator("[data-tab=library]")).to_have_attribute(
            "aria-pressed", "true"
        )
        button("文件原件").click()
        upload("过期前.txt", b"synthetic")
        downloads, receipts = [], []

        def expire(route):
            assert route.request.post_data_json["op"] == "download"
            response = route.fetch(max_redirects=0)
            assert response.ok and response.body() == b"synthetic"
            receipts.append(response.status)
            # Neither an explicit logout nor clearing the browser login
            # while a download is in flight may be undone by an old response.
            assert "set-cookie" not in response.headers
            if width == 1280:
                origin = page.url.split("/pages/")[0]
                expired = page.context.request.post(
                    origin + "/api/logout", data={}, headers={"Origin": origin}
                )
                assert expired.ok
            else:
                page.context.clear_cookies()
            route.fulfill(response=response)

        page.on("download", lambda d: downloads.append(d.suggested_filename))
        page.route("**/api/chat/space", expire, times=1)
        button("下载", named("过期前.txt")).click()
        expect(page.locator("#ai-auth-gate")).to_be_visible()
        expect(panel).not_to_be_visible()
        assert (
            receipts == [200] and not downloads and "过期前" not in panel.text_content()
        )
    assert not stream and not voices
    print(
        width,
        "originals, text, quota, download, PDF, filters, removal and isolation passed",
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--site", action="store_true")
    options = cli.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = Path(
        tempfile.mkdtemp(prefix="site-" if options.site else "front-", dir=OUTPUT)
    )
    print(target, flush=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--no-proxy-server", "--disable-background-networking"],
        )
        try:
            for w in (1280, 390):
                if options.site:
                    from tests.coach_materials_browser import exercise

                    exercise(chrome, w, target, None, workflow)
                else:
                    offline(chrome, target, w)
        finally:
            chrome.close()
