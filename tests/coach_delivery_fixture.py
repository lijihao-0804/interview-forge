"""Local Chrome with an isolated IF test site. Hold login separately from generation."""
import json
from pathlib import Path

from playwright.sync_api import expect

SHOTS = Path("output/playwright/coach-voice/v3")
# Slow /api/me on purpose. Capture the form transaction in the same JS task,
# the next animation frame, and before streaming bytes can possibly arrive.
PROBE = """() => {
  const fetch = window.fetch.bind(window);
  const composer = document.querySelector('#composer'), panel = document.querySelector('#messages');
  let start, before, time;
  const snapshot = () => {
    const nodes = panel.querySelectorAll('.user .bubble');
    const box = nodes[before]?.getBoundingClientRect(), rect=panel.getBoundingClientRect();
    return {ms:Math.round(performance.now()-start),count:nodes.length-before,
      visible:!!box && box.bottom>rect.top && box.top<rect.bottom,
      cleared:!document.querySelector('#messageInput').value};
  };
  window.fetch = async (uri, init) => {
    if (String(uri)==='/api/me' && window.probe && !probe.held) {
      probe.held=true;
      await new Promise(done=>setTimeout(done,650));
    }
    if (String(uri).endsWith('/stream') && window.probe) {
      probe.dispatch=snapshot();
      await new Promise(done=>setTimeout(done,250));
    }
    const response = await fetch(uri,init);
    if (!String(uri).endsWith('/stream') || !response.ok) return response;
    const parts = (await response.text()).replaceAll("\\r","").trim().split("\\n\\n");
    const bytes = new TextEncoder();
    return new Response(new ReadableStream({
      async start(controller) {
        for (const part of parts) {
          const frame=bytes.encode(part+"\\n\\n");
          controller.enqueue(frame);
          if (part.includes("message.start")) controller.enqueue(frame);
          if (part.includes("message.delta") && !probe.sawDelta) {
            probe.sawDelta=true;
            await new Promise(done=>window.finishReply=done);
          }
        }
        controller.close();
      }
    }),{headers:{"Content-Type":"text/event-stream"}});
  };
  composer.addEventListener('submit',()=>{
    before=panel.querySelectorAll('.user .bubble').length;start=performance.now();
    window.probe={};
    new MutationObserver((changes,watch)=>{
      if (panel.querySelectorAll('.user .bubble').length>before) {
        probe.domMs=Math.round(performance.now()-start);watch.disconnect();
      }
    }).observe(panel,{childList:true});
    requestAnimationFrame(()=>probe.frame=snapshot());
  },true);
  composer.addEventListener('submit',()=>probe.sameTask=snapshot());
}"""


def measure(page, width, label):
    page.evaluate(PROBE)
    text = "LRU 缓存命中时，为什么也要更新访问顺序？"
    entry = page.locator("#messageInput")
    entry.fill(text)
    if width == 390:
        page.locator("#send").click()
    else:
        entry.press("Enter")
    page.wait_for_function("probe.held && probe.frame")
    page.screenshot(path=SHOTS / f"{label}-waiting-{width}.png")
    page.locator("#status[data-phase=stream]").wait_for(state="attached")
    expect(page.locator(".message.assistant")).to_have_count(1)
    page.screenshot(path=SHOTS / f"{label}-streaming-{width}.png")
    page.evaluate("finishReply()")
    expect(page.locator("#send")).to_be_enabled()
    result = page.evaluate("probe")
    for stage in ("sameTask", "frame", "dispatch"):
        assert result[stage]["count"] == 1 and result[stage]["visible"] and result[stage]["cleared"], result
    expect(page.locator(".message.user .bubble")).to_have_text(text)
    expect(page.locator(".message.assistant .bubble")).to_have_text("考虑访问顺序。")
    print(label, width, result, flush=True)
    (SHOTS / f"{label}-{width}.json").write_text(json.dumps(result, indent=2),encoding="utf-8")
    return result


def check(page, site, shot, width, posts):
    measure(page, width, "after")
    assert len(posts) == 1 and site.counts() == (2, 1, 1)
    assert "page_context" not in posts[0]
    expect(page.locator("#deliveryNotice")).to_contain_text("回答已完成")
    # Check collection before the HTTP boundary, including encoded aliases.
    assert page.evaluate("""() => {
        const route = location.href;
        const s = getSelection();
        s.selectAllChildren(document.querySelector(".assistant .bubble"));
        const read = window.InterviewForgeAI.getPageContext;
        try {
          for (const path of ["/pages/ai-assistant.html", "/library/%2569nterview-qa-study/index.html",
                               "/library/development-history/index.html", "/pages/admin.html", "/cockpit.html"]) {
            history.replaceState(null, "", path);
            if (read() !== null) return false;
          }
          history.replaceState(null, "", "/library/algorithms/chapter-01.html");
          return read().selected_text === s.toString() && s.toString().length > 0;
        } finally {
          s.removeAllRanges();
          history.replaceState(null, "", route);
        }
    }""")
    page.emulate_media(reduced_motion="reduce")
    # Prevent any real dispatch of the second draft until cancellation has completed.
    page.evaluate("""() => {
      const next=window.fetch;
      window.fetch=(url,init)=>String(url)==='/api/me' && !window.unblock
        ? new Promise(resolve=>window.unblock=()=>resolve(next(url,init)))
        : next(url,init);
    }""")
    draft = "取消这条尚未发出的消息"
    entry = page.locator("#messageInput")
    if width == 390:
        # Simulate a keyboard that shrinks only visualViewport in mobile Chrome.
        page.evaluate("""() => {
          Object.defineProperty(visualViewport, "height", {value:475,configurable:true});
          visualViewport.dispatchEvent(new Event("resize"));
        }""")
        assert page.locator("#composer").evaluate("el=>el.getBoundingClientRect().bottom<=475")
    entry.fill("请换行")
    entry.press("Shift+Enter")
    expect(entry).to_have_value("请换行\n")
    for flag in ["repeat", "isComposing"]:
        entry.dispatch_event("keydown", {"key": "Enter", flag: True})
    expect(entry).to_be_enabled()
    assert len(posts) == 1
    entry.fill(draft)
    entry.press("Enter")
    page.wait_for_function("typeof window.unblock === 'function'")
    label = page.locator("[data-delivery=sending] .message-time")
    expect(label).to_be_visible()
    assert label.evaluate("el=>getComputedStyle(el,'::before').animationName") == "none"
    page.locator("#stop").click()
    expect(entry).to_have_value(draft)
    page.evaluate("unblock()")
    expect(page.locator(".message.user")).to_have_count(1)
    expect(page.locator("#send")).to_be_enabled()
    assert len(posts) == 1 and site.counts() == (2, 1, 1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
