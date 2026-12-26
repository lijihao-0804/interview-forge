"""Real local Chrome + WASM. Run with python -B -X utf8 -m tests.coach_ocr_browser.

No fixture files, accounts or network. A synthetic bitmap is printed to a
one-page PDF in RAM and rendered through the site's local PDF module.
"""
from __future__ import annotations

import base64
import gzip
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:18763"
MODULE = "/assets/coach-ocr.js"
VENDOR = "/assets/vendor/ocr/"
CORE = VENDOR + "tesseract-core-simd-lstm.js"
WASM = VENDOR + "tesseract-core-simd-lstm.wasm.gz"
LANG = [VENDOR + name + ".traineddata.gz" for name in ("chi_sim", "eng")]
ASSETS = {MODULE, CORE, WASM, *LANG, "/assets/coach-pdf.js",
          "/assets/vendor/pdfjs/pdf.min.js", "/assets/vendor/pdfjs/pdf.worker.min.js"}
CSP = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
       "font-src 'none'; img-src data: blob:; connect-src 'self'; base-uri 'none'")


def scan(browser):
    page = browser.new_page()
    page.route("**/*", lambda route: route.abort())
    try:
        page.set_content("""<!DOCTYPE html><meta charset=utf-8>
          <style>@page {size:900px 540px;margin:0} *{margin:0} img{display:block;width:900px}</style>
          <img alt="">""")
        page.evaluate("""async () => {
          const c = document.createElement("canvas");
          c.width=1350; c.height=810;
          const ctx=c.getContext("2d");
          ctx.fillStyle="white";ctx.fillRect(0,0,c.width,c.height);
          ctx.fillStyle="#413184";ctx.font="bold 52px Microsoft YaHei, sans-serif";
          ctx.fillText("项目工作记录",42,82);
          ctx.fillRect(36,111,1270,4);
          ctx.fillStyle="#121212";ctx.font="46px Microsoft YaHei, sans-serif";
          ctx.fillText("城市公交服务平台",38,206);
          ctx.fillText("负责系统开发和性能测试",38,292);
          ctx.fillText("订单查询服务",736,206);
          ctx.font="46px Arial";ctx.fillText("Project API 2026",736,292);
          ctx.fillStyle="#6843cd";ctx.fillRect(38,380,1260,158);
          ctx.fillStyle="#fff";ctx.font="44px Microsoft YaHei, sans-serif";
          ctx.fillText("数据分析报告",80,470);
          ctx.fillStyle="#121212";ctx.fillText("阅读原文并核对结果",38,692);
          document.images[0].src=c.toDataURL();
          await document.images[0].decode();
        }""")
        return base64.b64encode(page.pdf(prefer_css_page_size=True, print_background=True)).decode()
    finally:
        page.close()


MONITOR = """
{
  const live = new Set();
  const trace = window.trace = {pixels:[], active:()=>live.size, stops:0};
  window.Worker = class extends Worker {
    constructor(url,...args) {
      super(url,...args);
      if (new URL(url,location.href).pathname==="/assets/coach-ocr.js") live.add(this);
    }
    postMessage(data,...args) {
      if (live.has(this)) trace.pixels.push(data.pixels.byteLength);
      super.postMessage(data,...args);
    }
    terminate() { if (live.delete(this)) trace.stops++; super.terminate(); }
  };
}
"""


def check(browser, pdf, width):
    ctx = browser.new_context(viewport={"width": width, "height": 840}, service_workers="block")
    requests, blocked, errors = [], [], []
    tamper = False

    def route(r):
        req = r.request
        path = urlsplit(req.url).path
        if not req.url.startswith(ORIGIN + "/") or req.method != "GET" or path not in {"/", *ASSETS}:
            blocked.append(req.resource_type)
            return r.abort()
        requests.append(path)
        headers = {"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff"}
        if path == "/":
            return r.fulfill(content_type="text/html", headers=headers, body=(
                '<!DOCTYPE html><meta charset="utf-8"><canvas id="source"></canvas>'
                '<script src="/assets/coach-pdf.js"></script><script src="/assets/coach-ocr.js"></script>'))
        if tamper and path == WASM:
            binary = gzip.decompress((ROOT / path[1:]).read_bytes())
            broken = binary[:-1] + bytes([binary[-1] ^ 1])
            return r.fulfill(content_type="application/gzip", body=broken, headers=headers)
        if width == 390 and path in LANG:
            # Also exercise servers that deliver these files already decoded.
            return r.fulfill(content_type="application/gzip", headers=headers,
                             body=gzip.decompress((ROOT / path[1:]).read_bytes()))
        mime = "text/javascript" if path.endswith(".js") else "application/gzip"
        return r.fulfill(path=ROOT / path[1:], content_type=mime, headers=headers)

    ctx.route("**/*", route)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.on("console", lambda m: errors.append(m.type) if m.type == "error" else None)
    page.add_init_script(MONITOR)
    page.goto(ORIGIN)
    page.evaluate("""async pdf => {
      window.doc = await ForgeCoachPDF.parse(new File([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],"scan.pdf"));
      if (doc.pages.length!==1 || !doc.pages[0].needsOCR || doc.pages[0].text) throw Error("Expected image only");
      await doc.render(1,source);
      source.style.width = Math.min(innerWidth-32, source.width)+"px";
      window.leftBox={x:8,y:135,width:640,height:200};
      window.rightBox={x:705,y:135,width:618,height:200};
      window.bannerBox={x:56,y:399,width:600,height:122};
      window.recognize = async (region) => {
        const marks=[], start=performance.now();
        const result=await ForgeOCR.recognize(source,{region,onProgress:n=>marks.push(n)});
        if (marks[0]!==0 || marks.at(-1)!==1 || marks.length<4 ||
            marks.some((n,i)=> !Number.isFinite(n) || (i && n<=marks[i-1]))) throw Error("Progress");
        if (trace.active() || Object.keys(result).sort().join()!=="confidence,text") throw Error("Lifetime");
        return {...result,ms:Math.round(performance.now()-start)};
      };
    }""", pdf)
    assert page.evaluate("""async () => {
      const big=document.createElement("canvas"); big.width=2100; big.height=2100;
      for(const [canvas,options] of [[big,{}],[source,{region:{...leftBox,x:-1}}],
          [source,{region:{...leftBox,width:0}}],[source,{region:{...leftBox,x:1300}}],
          [source,{region:{...leftBox,y:0.8}}],[source,{signal:AbortSignal.abort()}]]) {
        try { await ForgeOCR.recognize(canvas,options); return false; }
        catch(e) { if(!/[一-龥]/.test(e.message)) return false; }
      }
      return !trace.active() && trace.pixels.length===0;
    }""")
    assert not any(p.startswith(VENDOR) for p in requests) and requests.count(MODULE) == 1
    full = page.evaluate("recognize()")
    assert all(phrase in full["text"] for phrase in
               ("项目工作记录", "城市公交服务平台", "订单查询服务", "系统开发", "2026", "数据分析报告")), full
    assert {CORE, WASM, *LANG} <= set(requests)
    left = page.evaluate("recognize(leftBox)")
    assert "城市公交服务平台" in left["text"] and "系统开发" in left["text"], left
    assert "订单" not in left["text"] and "2026" not in left["text"], left
    right = page.evaluate("recognize(rightBox)")
    assert "订单查询服务" in right["text"] and "Project API 2026" in right["text"], right
    assert "城市" not in right["text"] and "性能" not in right["text"], right
    banner = page.evaluate("recognize(bannerBox)")
    assert banner["text"] == "数据分析报告", banner
    samples = (full, left, right, banner)
    assert all(0 < row["confidence"] <= 100 for row in samples)
    assert page.evaluate("trace.pixels.slice(1)") == [640 * 200 * 4, 618 * 200 * 4, 600 * 122 * 4]
    assert page.evaluate("""async () => {
      const ac=new AbortController(), marks=[];
      const job=ForgeOCR.recognize(source,{signal:ac.signal,onProgress:n=>{
        marks.push(n);
        if (n>=.55) ac.abort();
      }});
      try {await ForgeOCR.recognize(source);return false;} catch(e) {if (!e.message.includes("正在")) return false;}
      try {await job;return false;} catch(e) {if (e.name!=="AbortError") return false;}
      const before=marks.length;
      if(trace.active() || trace.stops!==5 || marks.includes(1)) return false;
      const blank=document.createElement("canvas");
      const empty=await ForgeOCR.recognize(blank);
      return !empty.text && empty.confidence===0 && marks.length===before && !trace.active();
    }""")
    tamper = True
    assert page.evaluate("""async () => {
      try { await ForgeOCR.recognize(source);return false; }
      catch(e) {return e.message.includes("本机识别") && trace.active()===0 && trace.stops===7;}
      finally {doc.destroy();}
    }""")
    assert page.evaluate("""async () => localStorage.length===0 && sessionStorage.length===0 &&
      !(await indexedDB.databases()).length && !(await caches.keys()).length""")
    assert not blocked and not errors, (blocked, errors)
    print("viewport", width, "whole/left/right/banner (ms, confidence)",
          [(r["ms"], r["confidence"]) for r in samples], "7 workers released")
    ctx.close()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=[
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1",
        ])
        print("Chrome", browser.version)
        pdf = scan(browser)
        for width in (1280, 390):
            check(browser, pdf, width)
        browser.close()
        print("PASS: local WASM, lazy loading, PDF, crops, progress, abort, limits, integrity and no storage")


if __name__ == "__main__":
    main()
