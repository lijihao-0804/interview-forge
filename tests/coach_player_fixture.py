"""Real Chrome hit tests for the local public player. Run tests.coach_interactive_browser --replay."""

from playwright.sync_api import expect

FIRST = "演示一下两数之和怎么做的"
REPLAY = "再演示一下"


def first_press(page, index, touch):
    """Hit the actual rendered control once, without Playwright locator click retries."""
    card = page.locator(".message.assistant").nth(index).locator(".coach-player")
    expect(card).to_have_count(1)
    expect(card.locator(".teach-launch")).to_have_attribute("aria-expanded", "true")
    expect(card.locator(".teach-launch")).to_contain_text("#1 两数之和")
    # A child locator can be visible while the parent iframe is still hidden.
    expect(card).to_have_attribute("aria-busy", "false")
    frame = card.locator("iframe")
    expect(frame).to_be_visible()
    expect(frame).to_have_attribute("sandbox", "allow-scripts")
    # Chrome suspends rAF in offscreen sandbox documents on history restore.
    if not frame.evaluate("""f => {
        const r=f.getBoundingClientRect(), a=f.closest('.messages').getBoundingClientRect();
        return r.top < a.bottom && r.bottom > a.top;
    }"""):
        frame.scroll_into_view_if_needed()
    panel = card.frame_locator("iframe").locator(".panel.active")
    seek = panel.locator(".legacy-progress input")
    expect(seek).to_have_value("0")
    button = panel.locator(".btn-next")
    expect(button).to_be_enabled()
    button.scroll_into_view_if_needed()
    button.evaluate("""el => {
      window.pressEvents = [];
      for (const type of ['pointerdown','pointerup','click'])
        el.addEventListener(type, e => window.pressEvents.push([type,e.isTrusted]));
    }""")
    bounds = button.bounding_box()
    x = bounds["x"] + bounds["width"] / 2
    y = bounds["y"] + bounds["height"] / 2
    hit = frame.evaluate("""(f,[x,y]) => document.elementFromPoint(x,y) === f""", [x, y])
    child = button.evaluate("""el => {
      const r=el.getBoundingClientRect();
      return el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
    }""")
    assert hit and child
    if touch:
        page.touchscreen.tap(x, y)
    else:
        page.mouse.click(x, y)
    expect(seek).to_have_value("1")
    events = button.evaluate("() => window.pressEvents")
    assert events == [[kind, True] for kind in ("pointerdown", "pointerup", "click")]
    return {"input": "touch" if touch else "mouse", "x": round(x), "y": round(y),
            "hit_frame": hit, "hit_button": child, "events": events, "frame": [0, int(seek.input_value())]}


def check(page, site, shot, width, posts):
    mobile = width == 390
    for idx, text in enumerate((FIRST, REPLAY, "使用动画演示")):
        page.locator("#send:enabled").wait_for()
        editor = page.locator("#messageInput")
        editor.fill(text)
        if mobile:
            page.locator("#send").tap()
        else:
            editor.press("Enter")
        first_press(page, idx, mobile)
        assert not site.hub.sent
        shot("first-press-" + str(idx))
        if idx:
            previous = page.locator(".message.assistant").nth(idx-1)
            expect(previous.frame_locator("iframe").locator(".panel.active .legacy-progress input")).to_have_value("1")
        page.locator("#messages").evaluate("m => m.scrollTop=0")
    page.reload()
    first_press(page, 2, mobile)
    shot("restored")
    expect(page.locator(".coach-player")).to_have_count(3)
    assert not site.hub.sent and len(posts) == 3 and site.counts() == (6, 0, 3)
