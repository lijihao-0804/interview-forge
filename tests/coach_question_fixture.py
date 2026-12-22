"""Explicit selection and the real sandbox bridge. Run coach_interactive_browser --questions."""
from tests.test_coach_components import ANIMATION, EXAMPLE, SEQUENCE, TABLE, BARS
from tests.test_coach_motion import GRAPH, TRACE


def check(page, site, ask, shot, width, frames, posts):
    mark = page.locator("#coachQuestion")
    text = page.locator("#coachQuestionDetail")
    remove = page.locator("#removeQuestion")
    def select(card):
        n = len(posts)
        card.locator(".coach-ask").click()
        mark.wait_for()
        assert len(posts)==n
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        return text.inner_text()
    def detach():
        remove.click()
        mark.wait_for(state="hidden")
        assert not text.text_content()
    def check_body(body, block, frame, origin):
        assert set(body)=={"view_event","message","client_request_id"}
        raw = body["view_event"]
        assert raw["frame"]==frame and raw["block"]==block and len(raw["message_id"])==32
        assert "run_id" not in raw and "client_token" not in raw
        event = site.hub.sent[-1]["view_event"]
        assert event["run_id"]==list(site.hub.runs)[origin]
        assert {k:v for k,v in raw.items() if k!="message_id"}=={k:v for k,v in event.items() if k!="run_id"}
        assert mark.is_hidden() and not text.text_content()
        return raw
    unit = lambda kind: page.locator(f'.coach-unit-card[data-kind="{kind}"]').first
    ask("请用一张有向图配合表格、条形图和步骤序列演示。",[TABLE, BARS, SEQUENCE, GRAPH])
    first = page.locator(".message.assistant").first
    unit("table").locator(".coach-pick").last.click()
    assert "山风" in select(unit("table"))
    detach()
    unit("bars").locator(".coach-pick").last.click()
    assert "-5" in select(unit("bars"))
    assert "手推" in select(unit("sequence"))
    unit("graph").locator(".coach-seek").press("ArrowRight")
    assert "定型 C" in select(unit("graph"))
    unit("graph").locator(".coach-seek").press("End")
    assert "定型 C" in text.inner_text()  # The preview is a frozen point.
    unit("graph").evaluate("n=>n.scrollIntoView({block:'start'})")
    shot("graph-selection")
    body = ask("为什么会选这个节点？",[TRACE])
    check_body(body,3,1,0)
    assert first.locator(".coach-ask").count()==4
    unit("trace").locator("input").press("End")
    assert "放在它后面" in select(unit("trace"))
    check_body(ask("请再画一个移动零的例子。",[EXAMPLE]),0,2,1)
    example = page.locator(".teach[data-kind=array]").first
    example.locator('input[type=range]').press("ArrowRight")
    assert "[0,2,3,0]" in select(example)
    detach()
    example.locator(".teach-try").click()
    assert example.locator(".coach-ask").is_disabled()
    example.get_by_label("我的数组").fill("0, 753, 0, -14")
    example.locator(".teach-apply").click()
    example.locator('input[type=range]').press("End")
    assert "[0,753,0,-14]" in select(example)
    assert page.evaluate("!JSON.stringify([localStorage,sessionStorage]).includes('753,0,-14')")
    shot("custom-selection")
    raw = check_body(ask("为什么移动零还能保序？再演示第146题",[ANIMATION]),0,4,2)
    assert raw["sample"]==dict(EXAMPLE,input=[0,753,0,-14])
    player = page.locator(".coach-player").filter(has=page.locator(".teach-launch",has_text="#146"))
    assert "仅问题目" in select(player)
    detach()
    player.locator(".teach-launch").click()
    embedded = page.frame_locator(".teach-animation")
    player.get_by_role("button",name="问这步").wait_for()
    seek = embedded.locator(".dk-seek")
    assert embedded.locator('a.hot100-trace-switch, a[href*="checked-example"],script[src*="executions/routes.js"]').count()==0
    forward = embedded.get_by_role("button", name="下一步", exact=False).first
    before = int(seek.input_value())
    forward.click()
    assert int(seek.input_value()) == before+1
    seek.press("End")
    index = int(seek.input_value())-1
    assert index>0
    actual = embedded.locator(".dk-desc").text_content()
    cue = select(player)
    assert cue=="所选时刻的说明 · "+actual.split(". ",1)[1],(actual,cue)
    assert page.locator(".teach-animation").get_attribute("sandbox")=="allow-scripts"
    assert page.locator(".teach-animation").evaluate("n=>n.contentDocument===null")
    shot("animation-selection")
    raw = check_body(ask("请解释动画这步，之后演示第283题",[{"type":"animation","problem_id":283}]),0,index,3)
    assert raw["cue"]==actual.split(". ",1)[1]
    player.locator(".teach-launch").click()
    old = page.locator(".message.assistant").last.locator(".coach-player")
    old.locator(".teach-launch").click()
    old.get_by_role("button",name="问这步").wait_for()
    assert embedded.locator('a.hot100-trace-switch,script[src*="executions/routes.js"]').count()==0
    legacy = embedded.locator(".legacy-progress input:visible").first
    legacy.press("End")
    cue = select(old)
    assert "所选时刻" in cue, (cue,embedded.locator(".vis-msg:visible").all_text_contents())
    old.locator(".teach-launch").click()
    assert mark.is_hidden()
    assert len(posts)==5 and len(frames)==2
    if width == 390:
        for pid in (416,186):
            ask(f"请演示第{pid}题，并解释原理",[{"type":"animation","problem_id":pid}])
            current = page.locator(".message.assistant").last.locator(".coach-player")
            current.locator(".teach-launch").click()
            current.get_by_role("button",name="问这步").wait_for()
            slider = embedded.locator(".legacy-progress input:visible" if pid==416 else ".dk-seek")
            slider.press("End")
            info = select(current)
            assert "所选时刻" in info,(pid,info)
            if pid==416:
                assert info.endswith(embedded.locator("#desc1").text_content())
            detach()
            # Changed/invalid public descriptions and arbitrary window messages
            # cannot set a selection or resurrect the last good cue.
            embedded.locator("#desc1" if pid==416 else ".dk-desc").evaluate(
                "n=>{n.textContent='alert(1)'; parent.postMessage({type:'forge:coach-cue',point:{frame:99,cue:'假的'}},'*')}")
            assert mark.is_hidden()
            assert "仅问题目" in select(current)
            current.locator(".teach-launch").click()
    count = len(posts)
    select(unit("table"))
    page.reload()
    page.locator("#send:enabled").wait_for()
    assert mark.is_hidden() and site.counts()==(2*count,count,count)
    assert "春雨" in select(unit("table"))
    page.evaluate("""()=>{
      const previous=window.fetch;
      window.fetch=(url,options)=>{
        if(url!=='/api/me') return previous(url,options);
        window.fetch=previous;
        return new Promise(done=>{window.releaseAccount=()=>done(previous(url,options))});
      };
    }""")
    editor = page.locator("#messageInput")
    editor.fill("这行是怎么来的？")
    editor.press("Enter")
    page.wait_for_function("!!window.releaseAccount")
    page.locator("#stop").click()
    page.locator("#send:enabled").wait_for()
    assert mark.is_hidden() and len(posts)==count
    with page.expect_response("**/api/me"):
        page.evaluate("window.releaseAccount()")
    select(unit("table"))
    page.locator("#newSession").evaluate("n=>n.click()")
    mark.wait_for(state="hidden")
    first.wait_for(state="detached")
    assert not text.text_content() and len(posts)==count
    # The standalone reader still links to its own checked Python replay.
    reader = page.context.new_page()
    try:
        reader.set_default_timeout(4500)
        reader.goto("https://if-coach.invalid/books/hot100/05-可视化/链表演示.html?embed=1&mode=0146")
        link = reader.locator(".hot100-trace-switch")
        link.wait_for()
        assert link.get_attribute("href")=="assets/checked-example.html?problem=146"
        assert not reader.locator('script[src*="coach-player-cue"]').count()
    finally:
        reader.close()
    print(width,"confirmed selections, new cards, custom input, animation bridge and cleanup passed")
