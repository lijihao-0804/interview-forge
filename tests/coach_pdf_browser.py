"""Run with python -B -X utf8 -m tests.coach_pdf_browser (Chrome + Playwright).

Print artificial pages in memory. Fulfill only the reader and its two modules
from the working tree. No PDF paths, external server, account or network.
"""
from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:18763"
READER = "/assets/coach-pdf.js"
LIB = "/assets/vendor/pdfjs/pdf.min.js"
WORKER = "/assets/vendor/pdfjs/pdf.worker.min.js"
POLICY = ("default-src 'none'; script-src 'self'; worker-src 'self'; "
          "connect-src 'none'; font-src 'none'; img-src data: blob:; base-uri 'none'")


def synthetic_pages(browser):
    # Interleave the PDF text operators by row, including an unpaired left row.
    page = browser.new_page()
    page.route("**/*", lambda route: route.abort())
    try:
        page.set_content("""<!doctype html><meta charset=utf-8>
            <style>
              @page { size:600px 800px; margin:0 }
              * { margin:0; padding:0 }
              section { position:relative; width:600px; height:800px; break-after:page;
                        font:18px/32px "Microsoft YaHei","Noto Sans CJK SC",sans-serif }
              p { padding-left:30px }
              span { position:absolute; left:330px }
              img { width:520px; height:690px; margin-left:30px }
            </style>
            <section>
              <p>巡检记录<span>本月</span></p>
              <p>测量海水温度</p><p>第二次读数为 18.5 °C</p>
              <p><a href="http://127.0.0.1:18763/do-not-follow">查阅样本</a></p>
              <p>测试编号 TEST-4827</p>
            </section>
            <section>
              <p style="text-align:center">水质与温度记录</p>
              <p>左栏第一行<span>右栏第一行</span></p>
              <p>左栏第二行</p>
              <p>左栏第三行<span>右栏第二行</span></p>
              <p style="text-align:center">记录结束</p>
            </section>
            <section><img></section>
            <section><p>纸质附件</p><img></section>
            <section><p>末页文字保留</p></section>""")
        page.evaluate("""async () => {
          const c=document.createElement("canvas");
          c.width=640; c.height=850;
          const ctx=c.getContext("2d");
          ctx.fillStyle="#fff"; ctx.fillRect(0,0,c.width,c.height);
          ctx.fillStyle="#344299"; ctx.fillRect(20,30,600,90);
          ctx.font="36px sans-serif"; ctx.fillText("合成扫描样本",30,200);
          for (const img of document.images) { img.src=c.toDataURL(); await img.decode(); }
          await document.fonts.ready;
        }""")
        data = page.pdf(prefer_css_page_size=True, print_background=True)
        assert b"/ToUnicode" in data and b"/URI" in data
        return base64.b64encode(data).decode("ascii")
    finally:
        page.close()


def small_pdf(count, missing_map=False):
    # Keep the file tiny even for the page-limit test. A harmless alert action
    # in the catalog must never be launched by loading or rendering the page.
    kids = " ".join(f"{n + 3} 0 R" for n in range(count))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /JavaScript /JS (app.alert\\(1\\)) >> >>",
        f"<< /Type /Pages /Count {count} /Kids [{kids}] >>",
        *(["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << >> >>"] * count),
    ]
    if missing_map:
        assert count == 1
        # The ASCII heading alone must not hide an unresolvable body font.
        text = "BT /A 12 Tf 20 700 Td (Header) Tj 0 -40 Td /B 12 Tf <5355680f68079898> Tj ET"
        objects[2] = ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] "
                      "/Resources << /Font << /A 4 0 R /B 5 0 R >> >> /Contents 7 0 R >>")
        objects.extend([
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            "<< /Type /Font /Subtype /Type0 /BaseFont /Heiti /Encoding /UniGB-UTF16-H /DescendantFonts [6 0 R] >>",
            ("<< /Type /Font /Subtype /CIDFontType0 /BaseFont /Heiti "
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 5 >> >>"),
            f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
        ])
    data = "%PDF-1.7\n"
    offsets = []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{n} 0 obj\n{obj}\nendobj\n"
    start = len(data)
    data += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n"
    data += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    return data + f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"


def exercise(page, pdf):
    parsed = page.evaluate("""async b64 => {
      const bytes=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
      window.localFile = new File([bytes],"synthetic.pdf",{type:"application/pdf"});
      window.sample = await ForgeCoachPDF.parse(localFile);
      return sample.pages;
    }""", pdf)
    assert [row["page"] for row in parsed] == [1, 2, 3, 4, 5], parsed
    assert [row["columns"] for row in parsed] == [False, True, False, False, False], parsed
    assert [row["needsOCR"] for row in parsed] == [False, False, True, True, False], parsed
    assert "测量海水温度" in parsed[0]["text"] and "18.5" in parsed[0]["text"]
    assert parsed[1]["text"].splitlines() == [
        "水质与温度记录", "左栏第一行", "左栏第二行", "左栏第三行", "右栏第一行", "右栏第二行", "记录结束"
    ], parsed[1]
    assert parsed[2]["text"] == "" and parsed[3]["text"] == "纸质附件"
    assert parsed[4]["text"] == "末页文字保留"
    result = page.evaluate("""async () => {
      const canvas = document.querySelector("canvas");
      const pixels = () => {
        const {width:w,height:h}=canvas;
        const data=canvas.getContext("2d").getImageData(0,0,w,h).data;
        let dark=0;
        for(let i=0;i<data.length;i+=4) if (data[i]<170 && data[i+3]) dark++;
        return [w,h,dark];
      };
      const frames=[];
      for (const n of [1,2,3,4,5]) {
        await sample.render(n,canvas);
        frames.push(pixels());
      }
      await Promise.all([sample.render(3,canvas),sample.render(2,canvas)]);
      return {frames, last:pixels(), links:document.querySelectorAll("a,iframe,embed,object").length};
    }""")
    frames = result["frames"]
    assert result["links"] == 0 and result["last"] == frames[1], result
    assert all(0 < w <= 2048 and 0 < h <= 2048 and dark > 100 for w, h, dark in frames), result
    assert frames[2][2] > frames[1][2], result
    return frames


def lifecycle(page):
    result = page.evaluate("""async ([twenty,extra,partial]) => {
      const canvas = document.querySelector("canvas");
      const errors=[];
      async function fail(action) {
        try { await action(); } catch(e) { errors.push(e.message); return; }
        throw Error("Expected rejection");
      }
      await fail(()=>sample.render(0,canvas));
      await fail(()=>sample.render(6,canvas));
      const second = await ForgeCoachPDF.parse(localFile);
      await second.render(2,canvas);
      sample.destroy(); sample.destroy();
      if (!canvas.width) throw Error("Old owner erased another preview");
      await fail(()=>sample.render(1,canvas));
      const pending=second.render(3,canvas);
      second.destroy();
      await pending;
      if(canvas.width || canvas.height) throw Error("Late preview");
      await fail(()=>ForgeCoachPDF.parse(new File(["%PDF-broken"],"TEST-4827.pdf")));
      await fail(()=>ForgeCoachPDF.parse(new Blob([extra])));
      const missing=await ForgeCoachPDF.parse(new Blob([partial]));
      if (!missing.pages[0].text.includes("Header") || !missing.pages[0].needsOCR) {
        throw Error("Unresolved character map was missed");
      }
      missing.destroy();
      const max=5*1024*1024;
      const exact=await ForgeCoachPDF.parse(new Blob([twenty,new Uint8Array(max-twenty.length)]));
      if(exact.pages.length!==20 || exact.pages.some(p=>!p.needsOCR)) throw Error("Page limit");
      await exact.render(1,canvas);
      exact.destroy();
      return errors;
    }""", [small_pdf(20), small_pdf(21), small_pdf(1, missing_map=True)])
    assert len(result) == 5
    assert all("文档" in msg or "预览" in msg for msg in result), result
    assert all("TEST-4827" not in msg for msg in result)
    assert "20" in result[-1]


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=[
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1",
        ])
        pdf = synthetic_pages(browser)
        ctx = browser.new_context(service_workers="block")
        requests, denied, errors = [], [], []

        def route(request):
            url = request.request.url
            path = urlsplit(url).path
            if (not url.startswith(ORIGIN + "/") or request.request.method != "GET" or
                    path not in ("/", READER, LIB, WORKER)):
                denied.append(request.request.resource_type)
                return request.abort()
            requests.append(path)
            headers = {"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"}
            if path == "/":
                return request.fulfill(content_type="text/html", headers=headers, body=(
                    '<!doctype html><meta charset="utf-8"><canvas></canvas>'
                    f'<script src="{READER}"></script>'))
            return request.fulfill(path=ROOT / path[1:], content_type="text/javascript", headers=headers)

        ctx.route("**/*", route)
        page = ctx.new_page()
        page.add_init_script("""{
          const workers = new Set();
          window.openWorkerCount = () => workers.size;
          window.Worker = class extends Worker {
            constructor(...args) { super(...args); workers.add(this); }
            terminate() { workers.delete(this); super.terminate(); }
          };
        }""")
        page.on("dialog", lambda d: (errors.append("dialog"), d.dismiss()))
        page.on("pageerror", lambda _: errors.append("pageerror"))
        page.on("console", lambda msg: errors.append("console") if
                msg.type == "error" or "TEST-4827" in msg.text else None)
        page.goto(ORIGIN)
        assert page.evaluate("""async () => {
          for (const f of [new Blob(["non-pdf"]),new Blob([new Uint8Array(5*1024*1024+1)])]) {
            try { await ForgeCoachPDF.parse(f); return false; }
            catch (e) { if (!/[一-龥]/.test(e.message)) return false; }
          }
          return true;
        }""")
        assert requests == ["/", READER], requests
        frames = exercise(page, pdf)
        assert page.evaluate("openWorkerCount()") == 1
        lifecycle(page)
        page.wait_for_function("openWorkerCount()===0", timeout=3000)
        assert page.url == ORIGIN + "/" and not denied and not errors, (denied, errors)
        assert requests.count(LIB) == 1 and WORKER in requests, requests
        assert page.evaluate("localStorage.length===0 && sessionStorage.length===0")
        print("Chrome", browser.version, "synthetic mixed pages", len(frames), "canvas dark pixels",
              [frame[2] for frame in frames], "unexpected requests", len(denied))
        print("PASS: local modules, Chinese columns, OCR flags, 5 MiB / 20 pages, rendering, cleanup and actions")
        ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
