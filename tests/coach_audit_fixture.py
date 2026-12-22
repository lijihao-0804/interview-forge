"""Real Chrome, isolated IF accounts. Do not use a live model for these checks."""
import json

from tests.test_coach_components import TABLE


def check(page, site, ask, shot, width, posts):
    # The auth widget removes its public snapshot before the logout HTTP reply.
    # Do not focus the second tab after the selection, or a focus check can mask a stale view.
    peer = page.context.new_page()
    peer.goto("https://if-coach.invalid/assets/coach-animations.json")
    page.bring_to_front()
    me = site.client.get("/api/me").json()
    snapshot = json.dumps({"user": {"username": me["username"]}})
    key = "forge.auth.snapshot.v1"
    peer.evaluate("([k,v])=>localStorage.setItem(k,v)", [key, snapshot])
    ask("演示反转链表，配一张表格", [{"type":"example","kind":"linked_list"}, TABLE])
    panel = page.locator(".teach[data-kind=linked_list]")
    choose = panel.locator("select").first
    button = panel.locator(".coach-ask")
    table = page.locator(".coach-unit-card[data-kind=table]")
    preview = page.locator("#coachQuestion")
    button.click()
    preview.wait_for()
    assert "#206" in preview.inner_text() and "问原题" in button.inner_text()
    choose.select_option("1")
    assert preview.is_hidden() and button.is_disabled() and "#21 " in panel.inner_text()
    choose.select_option("2")
    assert button.is_disabled() and "#141 " in panel.inner_text()
    shot("local-variant")
    choose.select_option("0")
    assert button.is_enabled()
    table.locator(".coach-ask").click()
    preview.wait_for()
    label = preview.inner_text()
    choose.select_option("1")
    assert preview.is_visible() and preview.inner_text() == label
    page.locator("#messageInput").fill("不要在退出后保留我的问题")
    assert len(posts) == 1
    peer.evaluate("k=>localStorage.removeItem(k)", key)
    page.locator("#ai-auth-gate").wait_for()
    assert page.locator("#send").is_disabled() and not page.locator("#messageInput").input_value()
    assert not page.locator(".message,.action-card,.teach-reply,.coach-unit-card").count()
    assert preview.is_hidden() and not page.locator("#coachQuestionDetail").text_content()
    assert not page.evaluate("Object.keys(sessionStorage).some(k=>k.includes(':teaching:'))")
    assert len(posts) == 1
    shot("signed-out")
    peer.close()
    print(width, "local variant, independent question preview and cross-window sign-out passed")
