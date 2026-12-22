"""Checked by python -m tests.coach_interactive_browser --blocks."""
from tests.test_coach_components import ANIMATION, BARS, COMPOSE, EXAMPLE, SEQUENCE, TABLE


def check(page, site, ask, shot, width, frames):
    stacks = page.locator(".coach-composition")
    def send(text, parts):
        body = ask(text, parts)
        assert "study_mode" not in body and "learning_context" not in site.hub.sent[-1]
        assert site.hub.sent[-1]["presentation"] == "interactive-v1"

    # A new, unpinned conversation must not be sent to the legacy review backend.
    send(COMPOSE, [ANIMATION,SEQUENCE])
    first = stacks.first
    launch = first.locator(".teach-launch")
    launch.wait_for()
    assert not frames and first.locator(":scope > *").first.get_attribute("class") == "coach-player"
    assert first.locator('[aria-pressed=true]').inner_text().endswith("手推")
    shot("animation-sequence")
    launch.click()
    page.frame_locator(".teach-animation").locator(".dk-seek").wait_for()
    launch.click()

    send("陶艺课要依次经历捏坯、晾干、上釉、烧制。请用一个步骤序列展示，突出当前的上釉。",
         [dict(SEQUENCE,title="陶艺流程",items=["捏坯","晾干","上釉","烧制"],active=2)])
    units = stacks.nth(1).locator(".coach-unit")
    assert units.nth(2).get_attribute("aria-pressed") == "true"
    units.nth(2).press("End")
    assert units.nth(3).get_attribute("aria-pressed") == "true"
    stacks.nth(1).get_by_text("复位",exact=True).click()
    assert units.nth(2).get_attribute("aria-pressed") == "true"

    send("按甲、乙、丙的顺序，先画一张柱状图展示清晨气温（-8、-2、-5），"
         "再单独画一张柱状图展示午间气温（-3、0、2）。两图都用甲、乙、丙作标签，不要排序。",
         [BARS,dict(BARS,title="午间气温",values=[-3,0,2])])
    cards = stacks.nth(2).locator(".coach-unit-card")
    assert cards.locator("strong").all_text_contents() == ["清晨气温","午间气温"]
    a,b = cards.nth(0),cards.nth(1)
    assert a.locator(".negative").count() == 3 and b.locator(".zero").count() == 1
    assert a.locator(".coach-fill").evaluate_all("xs=>xs.map(x=>x.style.width)") == ["100%","25%","62.5%"]
    a.locator(".coach-pick").nth(1).click()
    assert a.locator(".is-current .coach-number").inner_text() == "-2"
    b.locator(".coach-pick").first.press("ArrowDown")
    assert b.locator(".is-current .coach-number").inner_text() == "0"
    b.get_by_text("重放",exact=True).click()
    b.get_by_text("暂停",exact=True).wait_for()
    b.locator(".coach-bar:last-child[aria-pressed=true]").wait_for()
    assert a.locator(".is-current .coach-number").inner_text() == "-2"
    shot("negative-bars")

    send("做一张中文小表格，列名依次是书名、册数、书架。第一行是春雨、3、东架，第二行是山风、1、西架。册数用整数。",[TABLE])
    grid = stacks.nth(3).locator("table")
    grid.get_by_text("西架").click()
    assert grid.locator("tr.is-current button").inner_text() == "山风"
    grid.locator("tr.is-current button").press("Home")
    assert grid.locator("tr.is-current button").inner_text() == "春雨"

    wide = dict(TABLE,title="移动零的三次写入", columns=["写入位置","读指针","原来的值","新的值","写入后前缀"],
                rows=[[0,1,0,2,"2"],[1,2,2,3,"2、3"],[2,3,3,0,"2、3、0"]])
    send("用移动零的例子展示步骤、写入位置和剩余次数。",[
        dict(SEQUENCE,title="处理顺序",items=["读取","移动","补零"]),wide,
        dict(BARS,title="写入完成后剩余次数",values=[0,0,0]),EXAMPLE])
    full = stacks.nth(4)
    assert full.locator(":scope > *").evaluate_all("xs=>xs.map(x=>x.dataset.kind||x.className)") == [
        "sequence","table","bars","coach-player"]
    assert full.locator(".zero").count() == 3
    assert full.locator(".teach-current").inner_text().endswith("[0, 2, 3, 0]")
    scroll = full.locator(".coach-scroll")
    if width < 500:
        assert scroll.evaluate("x=>x.scrollWidth>x.clientWidth")
        scroll.press("ArrowRight")
        page.wait_for_function("document.querySelectorAll('.coach-scroll')[1].scrollLeft>0")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    scroll.evaluate("x=>{x.scrollLeft=0;x.scrollIntoView({block:'center'})}")
    shot("four-blocks")
    send("做一个表格", [TABLE,dict(BARS,title="错误\u200b")])
    assert stacks.count()==5 and site.counts()==(12,6,6)
    # Lose the catalog on history reload. The accompanying sequence must
    # disappear with its animation, without affecting text or other replies.
    page.route("**/coach-animations.json?*", lambda route: route.abort(), times=1)
    page.reload()
    page.locator("#send:enabled").wait_for()
    answers = page.locator(".message.assistant")
    answers.nth(5).get_by_text("考虑访问顺序。").wait_for()
    answers.first.locator(".teach-reply").wait_for(state="detached")
    assert answers.first.get_by_text("考虑访问顺序。").count()==1 and stacks.count()==4
    assert site.counts()==(12,6,6)
    page.reload()
    page.locator("#send:enabled").wait_for()
    launch.wait_for()
    assert stacks.count()==5 and frames and len(frames)==1
    assert units.nth(2).get_attribute("aria-pressed")=="true"
    assert site.counts()==(12,6,6)
    # Detaching a conversation drops listeners on the old nodes and stops playback.
    old = units.nth(2).element_handle()
    units.nth(2).evaluate("n=>n.closest('section').querySelector('.coach-unit-control button:last-child').click()")
    page.locator("#newSession").evaluate("n=>n.click()")
    stacks.first.wait_for(state="detached")
    assert old.evaluate("""n=>{
      const parent=n.parentElement;
      const before=parent.querySelector('[aria-pressed=true]');
      parent.lastChild.click();
      return !n.isConnected && before===parent.querySelector('[aria-pressed=true]');
    }""")
    print(width, "all four public prompts, block order, keyboard, replay, table scrolling and release passed")
