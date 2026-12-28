// Run with Node and an installed Playwright module. All requests stay in this fixture.
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require(process.argv[2] || "playwright");
const root = path.resolve(__dirname, "..");
const origin = "https://if-coach.invalid";
const assets = new Set(["pages/ai-assistant.html", "assets/time-utils.js", "assets/ai-page-context.js",
  "assets/coach-voice.css", "assets/coach-voice.js", "assets/coach-voice-vad.js", "assets/coach-voice-practice.js",
  "assets/vendor/preact-signals-core-1.15.0.min.js", "assets/coach-components.js", "assets/coach-components.css", "assets/coach-motion.js",
  "assets/ai-assistant.js", "assets/ai-assistant.css", "assets/icons/icon-192.png", "assets/coach-question.js",
  "assets/coach-interactive.js", "assets/coach-teaching.css", "assets/coach-teaching.js", "assets/coach-cache.js", "assets/coach-arrays.js",
  "assets/coach-structures.js", "assets/coach-traces.js", "assets/practice-checker.js",
  "assets/coach-study.css", "assets/coach-study.js", "assets/coach-python-trace.js",
  "assets/coach-profile.css", "assets/coach-profile.js", "assets/coach-basis.js", "assets/coach-math.js",
  "assets/coach-lab.css", "assets/coach-lab.js", "assets/coach-roadmap.js",
  "assets/coach-evidence-map.css", "assets/coach-evidence-map.js", "assets/coach-ocr.js", "assets/coach-scan.js",
  "assets/coach-pdf.js", "assets/coach-projects.js", "assets/coach-documents.js", "assets/coach-documents.css", "assets/coach-materials.css", "assets/coach-materials.js",
  "assets/coach-apps.js", "assets/coach-apps.css", "assets/coach-retrain.css", "assets/coach-retrain.js"]);
const cache = new Map();
const shots = process.argv[3];
if (shots) fs.mkdirSync(shots, {recursive: true});
async function teaching(page, width) {
  const panel = page.locator("#teachingBoard");
  const pick = panel.getByLabel("选择演示题目");
  const shot = async kind => {
    await panel.scrollIntoViewIfNeeded();
    assert.ok(await panel.evaluate(n => n.scrollWidth <= n.clientWidth && n.closest(".messages").scrollWidth <= n.closest(".messages").clientWidth));
    assert.ok(await panel.evaluate(n => {
      const box = n.closest(".messages").getBoundingClientRect();
      const nav = n.querySelector(".teach-nav").getBoundingClientRect();
      return nav.top >= box.top - 1 && nav.bottom <= box.bottom + 1;
    }), kind + " navigation clipped");
    if (shots) await page.screenshot({path: path.join(shots, kind + "-" + width + ".png")});
  };
  assert.ok((await page.locator("#coachCommands summary").boundingBox()).height >= 40);
  await page.locator("#messageInput").fill("打开算法演示");
  await page.locator("#messageInput").press("Enter");
  await page.locator("#teachingBoard").waitFor();
  assert.equal(await pick.inputValue(), "lru_cache");
  for (let i = 0; i < 6; i++) await page.keyboard.press("ArrowRight");
  assert.match(await panel.innerText(), /淘汰键 1/);
  await panel.getByLabel("策略").selectOption("1");
  assert.match(await panel.innerText(), /淘汰键 3/);
  await panel.getByLabel("容量").selectOption("3");
  assert.equal(await panel.locator(".teach-cell").count(), 3);
  await shot("cache");
  await page.reload();
  await panel.waitFor();
  assert.equal(await panel.getByLabel("策略").inputValue(), "1");
  assert.equal(await panel.getByLabel("容量").inputValue(), "3");
  assert.match(await panel.innerText(), /淘汰键 3/);
  const next = panel.getByRole("button", {name:"下一步"});
  await pick.selectOption("binary_search");
  await next.click();
  assert.equal(await panel.locator(".teach-cell.active").innerText(), "7");
  await shot("binary");
  await panel.getByLabel("目标").selectOption("4");
  await panel.focus();
  await page.keyboard.press("End");
  assert.match(await panel.innerText(), /返回 -1/);
  await panel.getByRole("button", {name:"重置"}).click();
  assert.equal(await panel.getByLabel("演示进度").inputValue(), "0");
  await pick.selectOption("sliding_window");
  await next.click();
  await next.click();
  assert.equal(await panel.locator(".teach-cell.warn").innerText(), "b");
  assert.match(await panel.innerText(), /候选 b 在窗口内重复/);
  await shot("window");
  await next.click();
  assert.match(await panel.innerText(), /窗口外/);
  await page.getByRole("button", {name:"上一步"}).click();
  assert.match(await panel.innerText(), /上一个 b/);
  assert.equal(await pick.locator("option").count(), 10);
  const lastStep = async () => {await panel.focus(); await page.keyboard.press("End");};
  await pick.selectOption("array");
  await lastStep();
  assert.deepEqual(await panel.locator(".teach-cell").allInnerTexts(), ["1","3","2","0","0"]);
  await shot("array");
  await pick.selectOption("linked_list");
  await lastStep();
  assert.equal(await panel.locator(".teach-edge").count(), 2);
  assert.match(await panel.locator("svg").getAttribute("aria-label"), /1 → ∅，2 → 1，3 → 2/);
  await shot("list");
  const localView = () => page.evaluate(() => {
    const key = Object.keys(sessionStorage).find(k => k.includes(":teaching:"));
    return JSON.parse(sessionStorage.getItem(key)).view;
  });
  await panel.getByLabel("链表例题").selectOption("1");
  assert.match(await pick.getAttribute("title"), /扩展 #21 合并两个有序链表/);
  await lastStep();
  assert.match(await panel.innerText(), /合并结果是 1 → 2 → 3 → ∅/);
  await panel.getByLabel("链表例题").selectOption("2");
  await next.click();
  assert.equal(await panel.locator(".teach-edge.cycle").count(), 2);
  assert.match(await pick.getAttribute("title"), /扩展 #141 环形链表/);
  assert.deepEqual(await localView(), {v:1, kind:"linked_list", example_id:"linked_list-v1", problem_id:206});
  await shot("cycle");
  await page.reload();
  await panel.waitFor();
  assert.equal(await panel.getByLabel("链表例题").inputValue(), "2");
  assert.match(await panel.innerText(), /慢指针在 2，快指针在 3/);
  await pick.selectOption("tree");
  await panel.focus();
  for (let i=0; i<4; i++) await page.keyboard.press("ArrowRight");
  assert.equal(await panel.locator("circle").count(), 5);
  assert.equal(await panel.locator(".teach-edge").count(), 4);
  await shot("tree");
  await panel.getByLabel("遍历方式").selectOption("1");
  await lastStep();
  assert.match(await panel.innerText(), /调用栈 \[\]，输出 \[2, 4, 1, 5, 3\]/);
  await pick.selectOption("graph");
  await panel.getByLabel("加边 3 → 1").selectOption("1");
  assert.equal(await panel.locator(".teach-edge.cycle").count(), 2);
  await shot("graph");
  await lastStep();
  assert.match(await panel.innerText(), /存在环/);
  await panel.getByLabel("图算法").selectOption("1");
  assert.ok(await panel.getByLabel("加边 3 → 1").isHidden());
  await lastStep();
  assert.match(await panel.innerText(), /访问序 \[0, 1, 2, 3, 4\]/);
  await panel.getByLabel("图算法").selectOption("2");
  await lastStep();
  assert.match(await panel.innerText(), /访问序 \[0, 1, 3, 4, 2\]/);
  await shot("dfs");
  await pick.selectOption("dp");
  await next.click();
  await next.click();
  await shot("dp");
  await pick.selectOption("stack_queue");
  await panel.getByLabel("示例", {exact:true}).selectOption("2");
  await next.click();
  await next.click();
  assert.match(await panel.innerText(), /队首 \(/);
  await shot("queue");
  await panel.getByLabel("示例", {exact:true}).selectOption("4");
  await next.click();
  await next.click();
  await next.click();
  assert.equal((await localView()).problem_id, 20);
  assert.match(await pick.getAttribute("title"), /扩展 #739 每日温度/);
  await shot("monotonic");
  await lastStep();
  assert.match(await panel.innerText(), /等待天数 \[3, 2, 1, 0\]/);
  await pick.selectOption("code_trace");
  await lastStep();
  assert.match(await panel.locator("[aria-current=step]").innerText(), /break/);
  assert.match(await panel.innerText(), /pair = \(1, 2\)/);
  await shot("trace");
  await panel.locator("input[type=range]").press("ArrowLeft");
  assert.match(await panel.locator("[aria-current=step]").innerText(), /pair =/);
  await panel.focus();
  await page.keyboard.press("Escape");
  assert.equal(await panel.count(), 0);
  await page.locator("#messageInput").fill("打开算法演示");
  await page.locator("#messageInput").press("Enter");
  await page.locator("#teachingBoard").waitFor();
  await pick.selectOption("tree");
  assert.ok(await page.evaluate(() => Object.keys(sessionStorage).some(k => k.includes(":teaching:"))));
  const history = async title => {
    if (await page.locator("#historyToggle").isVisible()) await page.locator("#historyToggle").click();
    await page.locator(".session-item").filter({hasText:title}).click();
    await page.locator("#send:enabled").waitFor();
  };
  await history("普通对话");
  assert.equal(await panel.count(), 0);
  await history("缓存淘汰策略");
  assert.equal(await pick.inputValue(), "tree");
  await page.evaluate(() => {
    const key = Object.keys(sessionStorage).find(k => k.includes(":teaching:"));
    const data = JSON.parse(sessionStorage.getItem(key));
    data.view.code = "<img src='invalid' />";
    sessionStorage.setItem(key, JSON.stringify(data));
  });
  await page.reload();
  await page.locator("#send:enabled").waitFor();
  assert.equal(await panel.count(), 0);
  await page.locator("#messageInput").fill("打开算法演示");
  await page.locator("#messageInput").press("Enter");
  await page.locator("#teachingBoard").waitFor();
  console.log(width, "10 teaching templates, keyboard, reload, history, invalid view passed");
}
async function syntheticTurn(page, writes) {
  assert.deepEqual(writes, []);
  const board = page.locator("#teachingBoard");
  await board.getByLabel("选择演示题目").selectOption("binary_search");
  await board.getByRole("button", {name:"下一步"}).click();
  await page.locator("#messageInput").fill("解释比较次数");
  await page.evaluate(() => {
    const selection = window.getSelection();
    selection.selectAllChildren(document.querySelector("#teachingBoard .teach-question"));
    if (!selection.toString()) throw new Error("no teaching selection");
    if (window.InterviewForgeAI.getPageContext()) throw new Error("chat must not become its own page context");
    document.getElementById("composer").requestSubmit();
  });
  await page.getByText("合成流式终稿", {exact:true}).waitFor();
  await page.locator("#send:enabled").waitFor();
  assert.equal(await board.getByLabel("选择演示题目").inputValue(), "binary_search");
  assert.equal(await board.getByLabel("演示进度").inputValue(), "1");
  assert.equal(await page.locator(".bubble #teachingBoard").count(), 0);
  assert.equal(await page.locator("#teachingBoard").count(), 1);
  assert.ok(await page.evaluate(() => {
    const key = Object.keys(sessionStorage).find(k => k.includes(":teaching:"));
    const state = JSON.parse(sessionStorage.getItem(key));
    return state.anchor === "turn1" && Object.keys(state).sort().join() === "anchor,index,settings,view" &&
      Object.keys(state.settings).sort().join() === "sample,target" && window.ForgeTeaching.accepts(state.view);
  }));
  assert.deepEqual(writes, [["POST", "api/chat/sessions/coach_private/stream"]]);
}
function asset(name) {
  const file = path.join(root, name);
  if (!cache.has(name)) cache.set(name, fs.existsSync(file) ? fs.readFileSync(file)
    : execFileSync("git", ["-C", root, "show", "HEAD:" + name], {windowsHide: true}));
  return cache.get(name);
}
async function verify(browser, width) {
  const ctx = await browser.newContext({viewport: {width, height: 780}, serviceWorkers: "block"});
  const errors = [], writes = [];
  let user = "sample_one", enabled = true;
  const privateChat = {id: "coach_private", title: "缓存淘汰策略"};
  const response = process.argv.includes("--table") ?
    "|步骤|操作|左边界|右边界|当前窗口|执行前的缓存顺序|执行后的缓存顺序|\n"+
    "|---|---|---|---|---|---|---|\n|3|访问新字符|1|4|abcd|先移除左端的旧值|再把本轮字符追加到末尾|" :
    "试着把缓存写满，再读一次键 1。下一次写入时，哪个键会被淘汰？";
  const regular = {id: "coach_public", title: "普通对话"};
  await ctx.route("**/*", route => {
    const req = route.request(), url = new URL(req.url()), name = url.pathname.slice(1);
    const json = data => route.fulfill({json: data});
    if (url.origin !== origin) {errors.push("unexpected origin"); return route.abort();}
    if (assets.has(name)) {
      const ext = name.split(".").pop();
      return route.fulfill({body: asset(name), contentType: {
        js: "application/javascript", css: "text/css", html: "text/html; charset=utf-8", png: "image/png"
      }[ext]});
    }
    if (name === "favicon.ico") return route.fulfill({status: 204});
    if (req.method() !== "GET") writes.push([req.method(), name]);
    if (name === "api/me") return json({username: user});
    if (name === "api/chat/voice" && req.method() === "GET") return json({available:false,active:false});
    if (name === "api/chat/memories") return json({items: []});
    if (name === "api/chat/learning-access") {
      if (req.method() === "DELETE") enabled = false;
      return json({available: true, enabled, pending: 0});
    }
    const other = {id: "coach_second", title: "另一账号"};
    if (name === "api/chat/sessions") return json({items: user === "sample_two" ? [other] : enabled ? [privateChat, regular] : [regular]});
    if (user === "sample_two" && name === "api/chat/sessions/coach_second/messages") return json({session: other, items: []});
    if (user === "sample_two" && name === "api/chat/sessions/coach_second/actions") return json({items: [], receipts: []});
    for (const session of [privateChat, regular]) {
      const base = "api/chat/sessions/" + session.id;
      if (name === base + "/stream") {
        const body = req.postDataJSON();
        if (Object.keys(body).sort().join() !== "client_request_id,message") errors.push("teaching changed the chat request");
        const view = {v:1, kind:"tree", example_id:"tree-v1", problem_id:94};
        const event = (type, data) => "event: " + type + "\ndata: " + JSON.stringify(data) + "\n\n";
        return route.fulfill({contentType:"text/event-stream", body:
          event("message.start", {message_id:"turn2"}) +
          event("message.delta", {delta:"**合成流式终稿**", view}) +
          event("message.done", {message_id:"turn2", view})});
      }
      if (name === base + "/messages") return json({session, items: [
        {role: "assistant", content: session === privateChat ? response : "合成普通回复", metadata: {stream_message_id:"turn1"}}
      ]});
      if (name === base + "/actions") return json({proposals: true, items: [], receipts: session === privateChat ? [] : [
        {status: "unknown", action_id: "offline", confirmation_text: "仅测试", display: "尚未核实"}
      ]});
    }
    if (name === "api/chat/actions/offline") return json({status: "succeeded", display: "回执已核实"});
    errors.push("unexpected " + name);
    return route.abort();
  });
  async function open() {
    const page = await ctx.newPage();
    page.on("pageerror", err => errors.push(err.message));
    page.setDefaultTimeout(3200);
    await page.goto(origin + "/pages/ai-assistant.html");
    await page.getByText(response, {exact: true}).waitFor();
    return page;
  }
  try {
    if (process.argv.includes("--table")) {
      const page=await ctx.newPage();
      await page.goto(origin+"/pages/ai-assistant.html");
      const wrap=page.locator(".markdown-table-wrap");
      await wrap.waitFor();
      if (width<500) {
        await page.locator(".markdown-table-wrap[tabindex='0']").waitFor();
        assert.ok(await wrap.evaluate(el=>el.scrollWidth>el.clientWidth && el.closest("#messages").scrollWidth<=el.closest("#messages").clientWidth+1));
        assert.ok(await wrap.locator("th").evaluateAll(cells=>cells.every(c=>c.clientWidth>=60 && c.offsetHeight<60)));
        await wrap.focus();
        if (shots) await page.screenshot({path:path.join(shots,"table-"+width+".png")});
        await page.keyboard.press("ArrowRight");
        await page.waitForFunction(()=>document.querySelector(".markdown-table-wrap").scrollLeft>0);
      } else if (shots) await page.screenshot({path:path.join(shots,"table-"+width+".png")});
      assert.deepEqual(errors,[]);
      console.log(width,"seven-column table passed");
      return;
    }
    if (process.argv.includes("--trials")) {
      return await require("./coach_trial_fixture.cjs")(ctx,origin,width,shots,errors,writes,privateChat);
    }
    if (process.argv.includes("--profile")) {
      return await require("./coach_profile_fixture.cjs")(ctx,origin,width,shots,errors,root,process.argv[5]);
    }
    if (process.argv.includes("--study")) {
      return await require("./coach_study_fixture.cjs")(ctx, origin, width, shots, errors, writes, privateChat, regular);
    }
    if (process.argv.includes("--replies")) {
      return await require("./coach_reply_fixture.cjs")(ctx, origin, width, shots, errors, writes, privateChat, regular);
    }
    const first = await open(), second = await open();
    assert.equal(await first.evaluate(() => window.InterviewForgeAI.getPageContext()), null);
    await teaching(first, width);
    await syntheticTurn(first, writes);
    await first.locator("#messageInput").fill("旧草稿");
    await second.locator("#memoryButton").click();
    await second.locator("#learningRevoke").click();
    await second.getByText("合成普通回复", {exact: true}).waitFor();
    await first.getByText(response, {exact: true}).waitFor({state: "detached"});
    assert.equal(await first.locator("#teachingBoard").count(), 0);
    assert.ok(await first.evaluate(() => !Object.keys(sessionStorage).some(k => k.includes(":teaching:"))));
    assert.equal(await first.locator("#messageInput").inputValue(), "");
    assert.ok(!(await first.locator("body").textContent()).includes(privateChat.title));
    await first.getByText("合成普通回复", {exact: true}).waitFor();
    await first.getByRole("button", {name: "核对结果"}).click();
    await first.getByText("回执已核实", {exact: false}).waitFor();
    await first.locator("#messageInput").fill("打开算法演示");
    await first.locator("#messageInput").press("Enter");
    await first.locator("#teachingBoard").waitFor();
    await first.locator("#messageInput").fill("上个账号的草稿");
    user = "sample_two";
    // A fresh identity mismatch clears the transcript and reloads with
    // the second user's own history. Check after the new document is ready.
    await Promise.all([
      first.waitForEvent("domcontentloaded"),
      first.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true})))
    ]);
    await first.locator("#send:enabled").waitFor();
    assert.equal(await first.getByText("合成普通回复", {exact: true}).count(), 0);
    assert.equal(await first.locator("#teachingBoard").count(), 0);
    assert.ok(await first.evaluate(() => !Object.keys(sessionStorage).some(k => k.includes(":teaching:"))));
    assert.equal(await first.locator("#messageInput").inputValue(), "");
    assert.deepEqual(writes, [["POST", "api/chat/sessions/coach_private/stream"], ["DELETE", "api/chat/learning-access"]]);
    assert.deepEqual(errors, []);
    console.log(width, "cross-tab revoke, account transition and read-only receipt passed");
  } finally {await ctx.close();}
}
(async () => {
  const browser = await chromium.launch({channel: "chrome", headless: true});
  try {await Promise.all([1280, 390].map(width => verify(browser, width)));}
  finally {await browser.close();}
})().catch(err => {console.error(err); process.exitCode = 1;});
