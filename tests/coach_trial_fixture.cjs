// Only the test server supplies reply specifications. Trial data stays inside the real UI.
const assert = require("node:assert/strict");
const path = require("node:path");
module.exports = async function trials(ctx, origin, width, shots, errors, writes, session) {
  const page=await ctx.newPage();
  page.setDefaultTimeout(5500);
  page.on("pageerror", e=>errors.push(e.message));
  const base=origin+"/api/chat/sessions/"+session.id;
  const items=[["binary_search",704],["linked_list",206],["stack_queue",20]].map(([kind,problem_id],i)=>({
    session_id:session.id, role:"assistant", content:"例题 "+problem_id,metadata:{stream_message_id:"case"+i,
      usage:{backend:"agenthub"},teaching_view:{v:1,kind,example_id:kind+"-v1",problem_id}}
  }));
  await page.route(base+"/messages",r=>r.fulfill({json:{session,items}}));
  await page.goto(origin+"/pages/ai-assistant.html");
  const cards=page.locator(".teach-reply"), board=page.locator("#teachingBoard");
  const storage=()=>page.evaluate(()=>JSON.stringify([localStorage,sessionStorage]));
  const check=async(panel,name)=>{
    assert.ok(await panel.evaluate(n=>[n,...n.querySelectorAll(".teach-trial,.teach-cell,.teach-nav,.teach-stage")].every(el=>el.scrollWidth<=el.clientWidth+1)));
    await panel.scrollIntoViewIfNeeded();
    if(shots) await page.screenshot({path:path.join(shots,name+"-"+width+".png")});
  };
  const run=async(panel,text,goal)=>{
    await panel.locator(".teach-try").click();
    await panel.locator(".teach-trial input").first().fill(text);
    if(goal)await panel.getByLabel("查找目标").fill(goal);
    await panel.locator(".teach-trial input").last().press("Enter");
  };
  const search=cards.first();
  await search.locator(".teach-launch").click();
  const before=await storage();
  await run(search,"-891,0,13,90,107,208,302,423,534,645,750,876","645");
  await search.locator(".teach").press("End");
  assert.equal(await search.locator(".teach-title").innerText(),"返回 9");
  assert.equal(await storage(),before);
  await check(search.locator(".teach"),"binary-input");
  await search.locator(".teach-edit").click();
  await search.getByLabel("查找目标").fill("42");
  await search.locator(".teach-apply").click();
  await search.locator(".teach").press("End");
  assert.equal(await search.locator(".teach-title").innerText(),"返回 -1");
  await search.locator(".teach-close").click();
  assert.doesNotMatch(await search.textContent(),/891/);
  await page.reload();
  await search.locator(".teach-launch").click();
  assert.equal(await search.getByLabel("演示进度").inputValue(),"0");
  assert.equal(await search.locator(".teach-trial").count(),0);
  for(const [idx,key,choice,pid] of [[1,"list","1",21],[1,"list","2",141],[2,"mode","4",739]]) {
    const card=cards.nth(idx), launch=card.locator(".teach-launch");
    if(await launch.isVisible())await launch.click();
    await card.locator("[data-key="+key+"] select").selectOption(choice);
    await card.locator(".teach-close").click();
    assert.ok((await launch.innerText()).includes("#"+pid+" "));
    await page.reload();
    assert.ok((await launch.innerText()).includes("#"+pid+" "));
  }
  await page.locator("#messageInput").fill("打开算法演示");
  await page.locator("#messageInput").press("Enter");
  await page.locator("#teachingBoard").waitFor();
  const menu=board.getByLabel("选择演示题目");
  await menu.selectOption("binary_search");
  await run(board,"3,1","1");
  assert.match(await board.locator(".teach-validation").innerText(),/非降序/);
  await menu.selectOption("array");
  await run(board,"0, 8, 0, -53, 5");
  await board.press("End");
  assert.deepEqual(await board.locator(".teach-cell").allInnerTexts(),["8","-53","5","0","0"]);
  await board.locator(".teach-restore").click();
  assert.ok(await board.locator(".teach-try").isVisible());
  await menu.selectOption("sliding_window");
  await run(board,"汉字a123汉旗edc9");
  await board.getByLabel("演示进度").press("End");
  assert.match(await board.locator(".teach-title").innerText(),/最长长度 11/);
  assert.ok(await board.locator(".teach-nav").evaluate(bar=>{
    const rect=bar.closest("#messages").getBoundingClientRect();
    return [...bar.querySelectorAll("input,button")].every(control=>{
      const r=control.getBoundingClientRect();
      return r.top>=rect.top && r.bottom<=rect.bottom;
    });
  }));
  await board.locator(".teach-restore").click();
  await run(board,"茶4琴茶4a");
  await board.press("End");
  assert.match(await board.locator(".teach-title").innerText(),/最长长度 4/);
  await check(board,"window-input");
  assert.ok(!(await storage()).includes("茶4琴"));
  assert.deepEqual(writes,[]);
  let payload;
  await page.route(base+"/stream",r=>{
    payload=r.request().postDataJSON();
    return r.fulfill({contentType:"text/event-stream",body:'event: error\ndata: {"code":"coach_recover"}\n\n'});
  });
  await page.route(base+"/requests/*",r=>r.fulfill({json:{status:"completed"}}));
  await page.locator("#messageInput").fill("继续");
  await page.evaluate(()=>{
    window.getSelection().selectAllChildren(document.querySelector("#teachingBoard .teach-current"));
    document.getElementById("composer").requestSubmit();
  });
  await board.locator(".teach-trial").waitFor({state:"detached"});
  assert.ok(payload && !JSON.stringify(payload).includes("茶4琴") && !payload.page_context?.selected_text);
  await page.locator("#send:enabled").waitFor();
  await run(board,"新例新");
  await page.evaluate(()=>window.dispatchEvent(new StorageEvent("storage",{key:"forge-ai:access-change"})));
  await board.locator(".teach-trial").waitFor({state:"detached"});
  assert.doesNotMatch(await board.textContent(),/新例新/);
  assert.deepEqual(errors,[]);
  console.log(width,"custom input, keyboard, isolation, recovery and subexample captions passed");
};
