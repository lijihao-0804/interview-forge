"""Chrome checks via python -m tests.coach_interactive_browser --motion."""
from tests.test_coach_motion import GRAPH, TRACE, ZERO, ISOLATED, TABLE, SEQUENCE


def check(page, site, ask, shot, width, frames):
    def capture(locator, name):
        locator.evaluate("x=>x.scrollIntoView({block:'center'})")
        assert locator.evaluate("""x=>x.scrollWidth<=x.clientWidth+1 &&
          x.closest('#messages').scrollWidth<=x.closest('#messages').clientWidth+1 &&
          document.documentElement.scrollWidth <= innerWidth""")
        shot(name)

    trace = page.locator(".coach-motion[data-kind=trace]")
    graph = page.locator(".coach-motion[data-kind=graph]")
    ask("请图解第912题插入排序的过程，数组是 [1, 4, 2]。", [TRACE,SEQUENCE])
    assert site.hub.sent[-1]["presentation"] == "interactive-v1"
    assert trace.locator(".coach-origin").inner_text() == "模型推演，未运行"
    assert trace.locator(".coach-cell").count() == 3
    trace.get_by_role("button",name="下一步").click()
    assert trace.locator(".coach-cell").count() == 4
    assert "空位" in trace.locator("[aria-current=step]").inner_text()
    capture(trace,"trace")
    trace.locator("input").press("End")
    assert trace.locator(".coach-cell").count() == 3
    trace.get_by_text("重放",exact=True).click()
    trace.get_by_text("暂停",exact=True).wait_for()
    trace.locator(".coach-cell").nth(3).wait_for()
    trace.get_by_text("暂停",exact=True).click()
    trace.get_by_text("重置",exact=True).click()
    assert trace.locator("input").input_value() == "0"
    ask("请用带权有向图逐步演示 Dijkstra 从 A 出发的最短路。", [GRAPH,TABLE])
    card = graph.first
    assert "实算" in card.locator(".coach-origin").inner_text()
    assert card.locator(".teach-edge").count()==6 and card.locator(".teach-vertex").count()==5
    card.locator(".coach-seek").press("ArrowRight")
    assert card.locator(".teach-vertex.active text").first.text_content()=="C"
    assert card.locator("tbody tr").nth(1).locator("td").all_text_contents()==["2","C","暂定"]
    capture(card.locator(".coach-diagram") if width<500 else card,"graph")
    card.locator(".coach-seek").press("End")
    assert card.locator("tbody tr").last.locator("td").all_text_contents()==["∞","—","不可达"]
    assert card.locator("tbody tr").nth(3).locator("td").all_text_contents()==["6","C","刚定型"]
    card.locator("summary").click()
    assert card.locator("details span").count()==6
    capture(card.locator(".coach-distances"),"distances")
    ask("零权环应该如何处理？请分步展示。", [ZERO])
    graph.nth(1).locator("input").press("End")
    assert graph.nth(1).locator("tr[aria-current] th").inner_text()=="乙"
    ask("如果源点没出边会怎样？", [ISOLATED])
    assert graph.nth(2).locator("input").is_hidden()
    assert "不可达" in graph.nth(2).inner_text()
    bad = dict(GRAPH,steps=GRAPH["steps"][:-1])
    ask("再展示最短路和表格。", [TABLE,bad])
    assert page.locator(".message.assistant").last.locator(".teach-reply").count()==0
    assert not frames and site.counts()==(10,5,5)
    page.reload()
    trace.wait_for()
    card.wait_for()
    assert graph.count()==3 and trace.locator(".coach-seek").input_value()=="0"
    assert not frames and site.counts()==(10,5,5)

    # Eight long labels are keyed by index in the SVG and kept in full in the table.
    dense = dict(GRAPH, nodes=["长名字"*3+str(i) for i in range(8)], start=0,
                 edges=[[i,(i+1)%8,999] for i in range(8)]+[[(i+1)%8,i,999] for i in range(8)],
                 steps=[
                     {"node":0, "distances":[0,999,None,None,None,None,None,999],
                      "parents":[None,0,None,None,None,None,None,0]},
                     {"node":1, "distances":[0,999,1998,None,None,None,None,999],
                      "parents":[None,0,1,None,None,None,None,0]},
                     {"node":7, "distances":[0,999,1998,None,None,None,1998,999],
                      "parents":[None,0,1,None,None,None,7,0]},
                     {"node":2, "distances":[0,999,1998,2997,None,None,1998,999],
                      "parents":[None,0,1,2,None,None,7,0]},
                     {"node":6, "distances":[0,999,1998,2997,None,2997,1998,999],
                      "parents":[None,0,1,2,None,6,7,0]},
                     *[{"node":i,"distances":[0,999,1998,2997,3996,2997,1998,999],
                        "parents":[None,0,1,2,3,6,7,0]} for i in (3,5,4)]])
    ask("用八个长名称的顶点演示双向环最短路。", [dense])
    ring = graph.nth(3)
    ring.locator("input").press("End")
    assert ring.locator("tbody tr[aria-current] th").text_content()=="#4 "+dense["nodes"][4]
    assert ring.locator(".teach-edge").count()==16
    capture(ring.locator(".coach-diagram") if width<500 else ring,"ring")
    assert ring.evaluate("x=>x.scrollWidth<=x.clientWidth+1")

    # This synthetic user can revoke a conversation after an explicit, authorized read.
    assert site.client.post("/api/chat/learning-access",json={}).status_code==200
    ask("请查询我的第1题进度", [TRACE])
    assert "learning_context" in site.hub.sent[-1] and trace.count()==1
    trace.locator(".coach-ask").click()
    page.locator("#coachQuestion").wait_for()
    trace.get_by_text("播放",exact=True).click()
    old = trace.element_handle()
    assert site.client.delete("/api/chat/learning-access").status_code==200
    page.evaluate("window.dispatchEvent(new StorageEvent('storage',{key:'forge-ai:access-change'}))")
    trace.wait_for(state="detached")
    assert graph.count()==0 and page.locator(".coach-unit-card").count()==0
    assert page.locator("#coachQuestion").is_hidden() and not page.locator("#coachQuestionDetail").text_content()
    assert old.evaluate("""n=>{
      const seek=n.querySelector('input'), before=seek.value;
      n.querySelector('.coach-motion-nav button:nth-child(3)').click();
      return before===seek.value && !n.isConnected;
    }""")
    assert site.client.get(site.base+"/messages").status_code==404
    print(width, "dynamic trace, Dijkstra, playback, history, withdrawal and stale controls passed")
