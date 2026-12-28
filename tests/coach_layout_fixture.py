"""Local Chrome regression for the chat layout, using only synthetic conversations."""

from tests.test_coach_takeover import FIRST, old_receipt


def check_apps(page, width, shot, posts):
    """Real controls + synthetic account. Opening a tool never sends the draft."""
    node = page.locator
    mobile = width <= 760
    more = node("#appMore" if mobile else "#appBrowse")
    repo = node("#appGitHub" if mobile else "#appShortcuts [data-app=repo]")
    editor = node("#messageInput")
    editor.fill("先保留我的问题")
    repo.click()
    node("#projectRepo").wait_for()
    shot("github")
    node("#materialsClose").click()
    more.click()
    node("#appCatalog").evaluate("el => Promise.all(el.getAnimations().map(a => a.finished))")
    shot("apps")
    pin = node("#appChoices [data-app=pdf] + .app-pin")
    assert pin.get_attribute("aria-pressed") == "true"
    pin.click()
    page.keyboard.press("Escape")
    assert more.evaluate("el => el === document.activeElement")
    assert node("#appShortcuts [data-app=pdf]").is_hidden()
    assert editor.input_value() == "先保留我的问题" and not posts
    editor.fill("")
    page.reload()
    node("#send:enabled").wait_for()
    more.click()
    assert pin.get_attribute("aria-pressed") == "false"
    pin.click()
    node("#appChoices [data-app=pdf]").click()
    node("#projectPDF").wait_for(state="attached")
    node("#materialsClose").click()
    more.click()
    node("#appChoices [data-app=actions]").click()
    node("#coachCommands[open] .command-menu").wait_for()
    page.keyboard.press("Escape")
    if mobile:
        node("#historyToggle").click()
        node("#sessionDrawer [data-app=repo]").click()
        node("#projectRepo").wait_for()
        assert not node("#sessionDrawer").is_visible()
        node("#materialsClose").click()
    else:
        node("#railToggle").click()
        node("#appGitHub").click()
        node("#projectRepo").wait_for()
        node("#materialsClose").click()
        node("#railToggle").click()
    assert not posts


def check(page, site, shot, width, posts):
    # Include older, local-only history in the same account. Reload the selected empty thread.
    for i, question in enumerate(("单调栈的入栈顺序", "LRU 缓存淘汰策略", "链表反转的边界", "滑动窗口怎么收缩？")):
        sid = site.client.post("/api/chat/sessions", json={}).json()["id"]
        old_receipt(site, sid, question, "history-" + str(i))
    page.reload()
    node = page.locator
    ready = node("#send:enabled")
    ready.wait_for()
    editor = node("#messageInput")
    example = node("#pairExample")
    example.wait_for()
    page.mouse.move(2, 2)
    shot("home")
    check_apps(page, width, shot, posts)
    example.click()
    assert editor.input_value() == FIRST and not posts
    editor.fill("保留草稿")
    example.click()
    assert editor.input_value() == "保留草稿" and not posts
    node("#coachCommands > summary").click()
    menu = node(".command-menu")
    menu.wait_for()
    assert menu.bounding_box()["y"] >= 0
    assert menu.bounding_box()["y"] + menu.bounding_box()["height"] <= editor.bounding_box()["y"]
    page.keyboard.press("Escape")
    assert menu.is_hidden() and editor.input_value() == "保留草稿" and not posts

    if width <= 760:
        node("#historyToggle").click()
        shot("drawer")
    else:
        node("#railToggle").click()
        assert node("#sessionPanel").is_hidden()
        node("#railToggle").click()
    search = node("#sessionSearch")
    search.fill("lru")
    assert node(".session-item:visible").count() == 1
    assert "LRU" in node(".session-item:visible").inner_text()
    search.fill("无匹配")
    assert node("#noMatches").is_visible()
    search.fill("")
    if width <= 760:
        node("#drawerClose").click()
    assert not posts
    # Use the real dispatcher and persistence with a deterministic, offline model answer.
    complete = site.hub.complete
    answer = "## 二分查找的区间缩减\n\n先看中点 **12**。数组有序，左边的数都小于 29，所以接下来只查右半段。"

    def finish(rid):
        complete(rid)
        site.hub.runs[rid]["final_output"] = answer

    site.hub.complete = finish
    site.hub.complete_fields = {"interactive_view": {"v": 1, "blocks": [
        {"type": "example", "kind": "binary_search", "input": [2, 4, 9, 12, 13, 17, 31], "target": 29}
    ]}}
    editor.fill("用有序数组 [2,4,9,12,13,17,31] 演示二分查找 29")
    editor.press("Enter")
    node(".teach[data-kind=binary_search]").wait_for()
    ready.wait_for()
    assert len(posts) == 1
    assert node(".message.assistant .copy-reply").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.mouse.move(2, 2)
    def check_title():
        page.wait_for_function("""() => document.querySelector('#chatTitle').textContent === '二分查找的区间缩减'
            && document.querySelector('.session-item.active .session-title')?.textContent === '二分查找的区间缩减'""")

    check_title()
    shot("conversation")
    node("#appGitHub" if width <= 760 else "#appShortcuts [data-app=repo]").click()
    node("#projectRepo").wait_for()
    node("#materialsClose").click()
    assert len(posts) == 1
    # Observe clipboard text within this browser context only.
    page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async text => {window.lastCopy = text;}}
    })""")
    node(".copy-reply").click()
    assert page.evaluate("window.lastCopy") == answer.removeprefix("## ").replace("**", "").replace("\n\n", "\n")
    node(".coach-ask").click()
    node("#coachQuestion").wait_for()
    assert not editor.input_value() and len(posts) == 1
    assert node("#coachQuestion").bounding_box()["y"] < editor.bounding_box()["y"]
    node("#removeQuestion").click()
    node("#themeSlot button").click()
    node("#themeSlot button").click()
    page.mouse.move(2, 2)
    page.wait_for_selector("html[data-theme=dark]")
    shot("dark")
    node("#themeSlot button").click()
    answer = "先查补数，再记录下标。\n\n```python\nseen = {}\nfor i, x in enumerate(nums):\n    if target - x in seen:\n        return [seen[target - x], i]\n    seen[x] = i\n```"
    site.hub.complete_fields = {}
    editor.fill("给我一段两数之和的 Python 代码")
    editor.press("Enter")
    node(".message.assistant pre code").wait_for()
    ready.wait_for()
    node(".code-block .hljs-keyword").first.wait_for()
    shot("code")
    node(".copy-code").click()
    assert page.evaluate("window.lastCopy") == answer.split("python\n")[-1].split("\n```")[0]
    node("#messages").evaluate("el => el.scrollTop = 0")
    latest = node("#jumpLatest")
    latest.wait_for()
    assert latest.bounding_box()["y"] >= node("#composer").bounding_box()["y"]
    latest.click()
    node("#jumpLatest").wait_for(state="hidden")
    assert node("#messages").evaluate("el => el.scrollHeight - el.scrollTop - el.clientHeight <= 1")
    page.reload()
    ready.wait_for()
    check_title()
    assert node(".copy-reply").count() == 2 and len(posts) == 2
    if width > 760:
        node("#railToggle").click()
    node("#quickNew").click()
    example.wait_for()
    assert not editor.input_value() and not node(".message").count()
    assert len(posts) == 2
    count = len(site.hub.sent)
    example.click()
    node("#send").click()
    node(".coach-player iframe").wait_for()
    ready.wait_for()
    assert len(posts) == 3 and posts[-1]["message"] == FIRST and len(site.hub.sent) == count
    page.wait_for_function("() => document.querySelector('#chatTitle').textContent === '两数之和 · 动画'")
    if width <= 760:
        node("#historyToggle").click()
    else:
        node("#railToggle").click()
    search.fill("LRU")
    node("#appBrowse").click()
    node("#appCatalog[open]").wait_for()
    page.evaluate("""window.dispatchEvent(new StorageEvent('storage', {
        key: 'forge.auth.snapshot.v1', newValue: null
    }))""")
    assert search.input_value() == "" and not node(".session-item, .message").count()
    assert node("#appCatalog").is_hidden() and node("#appGitHub").is_disabled()
    print(width, "history, sample, theme, code, clipboard, scroll and logout passed")
