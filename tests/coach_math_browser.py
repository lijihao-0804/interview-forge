"""Local Chrome check for streamed, copied and restored equations. No live model."""

import json
import os
import secrets
import time
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from tests import coach_latency_browser as upstream
from tests.coach_gateway_browser import PROBE
from tests.coach_voice_browser import open_browser_context, serve, sync_playwright
from tests.test_ai_chat import AIChatContractTests

OUT = Path("output/playwright/coach-voice/gw6-math")
LEAD = "先算联合概率，再除以总概率。"
PROBABILITY = r"""\[
P(B\cap D\mid A) = \frac{0.019}{0.05944} \approx 0.31965
\]"""
ANSWER = LEAD + "\n\n" + PROBABILITY + r"""

**结论**　条件概率约为 \(\boxed{31.97\%}\)。

把 \(P(\text{乙且次品}\mid A)\) 写成分式，可以看清分母。再比较 $x_i^2$ 与 \(\sqrt{y}\)。

`\frac{a}{b}` 是输入格式。单价 $5 和 $8 不需要排版。"""
WIDE = r"""$$
S = 0.5 \times 0.01 \times 0.95
+ 0.2 \times 0.04 \times 0.98 + 0.3 \times 0.03 \times 0.96
$$"""
EDGE = r"""| 指标 | 取值 |
| --- | --- |
| 概率 | \(P(A|B)\) |

```tex
\[\frac{a}{b}\]
```

[说明](#reference) 与 \(a_1+a_2\)。保留 \$x\$ 和 \(\href{javascript:alert(1)}{x}\)。

\(\text{<img src=x onerror=alert(1)>}\)

\[\frac{a}\]

""" + "\\(" + "{" * 40 + "x" + "}" * 40 + r"\)"


def exercise(browser, width, folder):
    with ExitStack() as stack:
        test = AIChatContractTests()
        test.setUp()
        stack.callback(test.tearDown)
        token = secrets.token_hex(32)
        hub = upstream.DelayedCoach(token)
        hub.scenario = "bound"
        port = stack.enter_context(serve(hub.app))
        assert port not in (18084, 18184)
        stack.enter_context(patch.dict(os.environ, IF_CHAT_BACKEND="agenthub", IF_VOICE_ENABLED="0",
                                       IF_COACH_TOKEN=token, IF_COACH_LOOPBACK_PORT=str(port)))

        async def local(scope, receive, send):
            await hub.site(scope, receive, send)

        origin = f"http://127.0.0.1:{stack.enter_context(serve(local))}"
        ctx = open_browser_context(browser, origin, test, width)
        stack.callback(ctx.close)
        ctx.add_init_script("""Object.defineProperty(navigator, "clipboard", {value:{
          writeText:async text=>{window.copied=text;}
        }})""")
        page = ctx.new_page()
        page.set_default_timeout(9000)
        errors = []
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        page.on("request", lambda r: errors.append("external") if not r.url.startswith(origin + "/") else None)
        page.goto(origin+"/pages/ai-assistant.html", wait_until="domcontentloaded")
        page.locator("#send:enabled").wait_for()
        page.evaluate(PROBE, {"index": 0, "expected": LEAD[0]})

        def ask(reply, prompt):
            with patch.object(upstream, "LEAD", LEAD), patch.object(upstream, "TAIL", reply[len(LEAD):]):
                page.locator("#messageInput").fill(prompt)
                page.locator("#send").click()
                page.wait_for_function("""answer=>{
                    const b=document.querySelectorAll('.message.assistant .bubble');
                    return b[b.length-1]?._rawText===answer &&
                      !b[b.length-1].classList.contains("streaming") &&
                      document.querySelector("#status").dataset.phase==="ready";
                }""", arg=reply)

        ask(ANSWER, r"请解释 \(\frac{a}{b}\) 在条件概率里的含义。")
        page.wait_for_function("coachPaint.final != null")
        painted = page.evaluate("coachPaint")
        assert painted["streaming"] and painted["visible"] < painted["final"]
        bubble = page.locator(".message.assistant .bubble").first
        page.screenshot(path=folder/f"answer-{width}.png")
        assert page.locator(".message.user math").count() == 0
        assert not errors, errors
        assert bubble.locator("math").count() == 5 and bubble.locator("math mfrac").count() == 1
        assert bubble.locator("msubsup,msqrt").count() == 2
        assert r"\frac{a}{b}" == bubble.locator("code").text_content()
        assert "$5 和 $8" in bubble.text_content()
        assert bubble.locator("strong").text_content() == "结论"
        assert "31.97%" in bubble.locator("math").nth(1).text_content()
        page.locator(".copy-reply").first.click()
        page.wait_for_function("!!window.copied")
        copied = page.evaluate("window.copied")
        assert PROBABILITY in copied and r"$x_i^2$" in copied and r"\(\boxed{31.97\%}\)" in copied
        page.reload(wait_until="domcontentloaded")
        bubble.locator("mfrac").wait_for()
        assert bubble.locator("math").count() == 5 and len(hub.sent) == 1
        ask(LEAD + "\n\n" + WIDE + "\n\n" + EDGE, "请举一个算例。")
        other = page.locator(".message.assistant .bubble").last
        assert other.locator("math").count() == 4
        assert other.locator("td").count() == 2 and other.locator("td math").count() == 1
        assert other.locator("pre math,a math,script,img,iframe,svg,math a").count() == 0
        assert other.locator("pre code").text_content() == r"\[\frac{a}{b}\]"
        assert other.locator("a").count() == 1 and other.locator("a").get_attribute("href") == "#reference"
        assert r"\href{" in other.text_content() and r"\[\frac{a}\]" in other.text_content()
        assert r"\$x\$" in other.text_content() and "{" * 40 in other.text_content()
        wide = other.locator(".coach-math-block").first
        wide.scroll_into_view_if_needed()
        if width == 390:
            page.wait_for_function("""()=>[...document.querySelectorAll('.coach-math-block')]
                .some(n=>n.tabIndex===0 && n.scrollWidth>n.clientWidth)""")
            wide.focus()
            wide.press("ArrowRight")
            page.wait_for_function("""()=>document.activeElement.scrollLeft>0""")
        assert page.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth &&
             [...document.querySelectorAll('#messages,.message.assistant .bubble')]
             .every(b=>b.scrollWidth<=b.clientWidth+1)""")
        page.screenshot(path=folder/f"edges-{width}.png")
        # Detached DOM stress cases use the deployed renderer without another request.
        limits = page.evaluate(r"""() => {
          function count(text) {
            const item = window.ForgeCoachMath.prepare(text);
            if (!item) return 0;
            const root = document.createElement("div");
            root.textContent = item.source;
            item.mount(root);
            return root.querySelectorAll("math").length;
          }
          const wrap = value => "\\(" + value + "\\)";
          const bad = ["\\includegraphics{x}", "\\style{color:red}{x}", "\\htmlClass{a}{b}",
                       "\\def\\foo{x}", "\\constructor", "\\require{url}", "x^2^3", "a".repeat(2050)];
          return {
            invalid: bad.reduce((n, value)=>n+count(wrap(value)),0),
            equations: count(wrap("x").repeat(70)),
            nested: count(wrap("\\sqrt{".repeat(24)+"a"+"}".repeat(24))),
            recovered: count("\\[unclosed \\[\\frac{1}{3}\\]"),
            text: count("`$x$` [\\(x\\)](#ref)\n```\n$y$\n```"),
            collision: count("\uE0000\uE001" + wrap("z"))
          };
        }""")
        assert limits == dict(invalid=0, equations=48, nested=0, recovered=1, text=0, collision=0), limits
        assert len(hub.sent) == 2 and not errors, errors
        return {"width": width, "timing": painted, "math": 5, "copy": True, "restored": True,
                "safety": True, "limits": limits, "wide_scroll": wide.evaluate("e=>e.scrollWidth>e.clientWidth")}


def main():
    assert __debug__
    folder = OUT/time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    print(folder, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--disable-background-networking", "--no-proxy-server"])
        try:
            rows = [exercise(browser, width, folder) for width in (1280, 390)]
            result = {"chrome": browser.version, "loopback": True, "rows": rows}
            (folder/"result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
            print(result)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
