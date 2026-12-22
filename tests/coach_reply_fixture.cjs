// The outer Chrome fixture serves the checked-in page and blocks external requests.
const assert = require("node:assert/strict");
const path = require("node:path");

module.exports = async function checkReplies(ctx, origin, width, shots, errors, writes, session, other) {
  const page = await ctx.newPage();
  page.setDefaultTimeout(5000);
  page.on("pageerror", error => errors.push(error.message));
  const base = origin + "/api/chat/sessions/" + session.id;
  const view = (kind, problem_id) => ({v:1, kind, example_id:kind + "-v1", problem_id});
  const lru = view("lru_cache", 146), tree = view("tree", 94);
  const usage = {backend:"agenthub", input_tokens:12, output_tokens:6};
  const rows = [];
  const frame = (name, data) => "event: " + name + "\ndata: " + JSON.stringify(data) + "\n\n";
  const waiting = [];
  const posted = [];
  let seq = 0;
  await page.route(base + "/messages", route => route.fulfill({json:{session, items:rows}}));
  await page.route(base + "/requests/*", route => route.fulfill({json:{status:"completed", message_id:String(seq)}}));
  await page.route(base + "/stream", async route => {
    const payload = route.request().postDataJSON();
    posted.push(payload);
    if ("presentation" in payload || "teaching_view" in payload) errors.push("client set presentation");
    const id = String(++seq);
    const result = await new Promise(resolve => waiting.push(resolve));
    const done = {usage, message_id:id, teaching_view:result.view};
    if (result.wrongId) done.message_id = "other";
    const text = result.text || "合成讲解";
    if (!result.wrongId) {
      rows.push({role:"user", session_id:session.id, content:payload.message});
      rows.push({role:"assistant", session_id:session.id, content:text,
        metadata:{usage, stream_message_id:id, teaching_view:result.view}});
    }
    await route.fulfill({contentType:"text/event-stream", body:
      frame("message.start", {message_id:id, teaching_view:tree}) +
      frame("message.delta", {delta:text, teaching_view:tree}) +
      (result.recover ? frame("error", {code:"coach_reload",message:"正在同步完整回复。"}) :
        frame("message.done", done) + frame("message.done", {...done,teaching_view:tree}))});
  });
  async function start(text) {
    await page.locator("#messageInput").fill(text);
    const post = page.waitForRequest(base + "/stream");
    await page.locator("#send").click();
    await post;
    for (let i = 0; i < 100 && !waiting.length; i++) await new Promise(resolve => setImmediate(resolve));
    assert.equal(waiting.length, 1);
  }
  async function finish(result) {
    waiting.shift()(result);
    await page.locator("#send:enabled").waitFor();
  }
  const capture = async name => {
    assert.ok(await page.locator("#messages").evaluate(node => node.scrollWidth <= node.clientWidth));
    if (shots) await page.screenshot({path:path.join(shots, name + "-" + width + ".png")});
  };
  const hosts = page.locator(".message.assistant .message-content > .teach-reply");
  const cache = page.locator(".teach-reply .teach[data-kind=lru_cache]");
  const capacity = cache.getByLabel("容量");
  await page.goto(origin + "/pages/ai-assistant.html");
  await page.locator("#teachingOpen").waitFor();
  await start("LRU 缓存怎么决定淘汰谁？");
  await finish({view:lru, text:"先把最近使用的键移到左边。写入新键前，观察最右边的键。"});
  await cache.waitFor();
  assert.equal(await hosts.count(), 1);
  assert.equal(await page.locator(".bubble .teach, .teach-reply .action-card").count(), 0);
  await cache.focus();
  for (let i=0;i<4;i++) await page.keyboard.press("ArrowRight");
  assert.match(await cache.innerText(), /淘汰键 2/);
  await capture("answer");
  await start("二叉树的中序遍历为什么需要栈？");
  await capacity.selectOption("3");
  await capacity.focus();
  await finish({view:tree, text:"显式栈会保留尚未访问的祖先。沿左边走到底，再弹出栈顶。"});
  assert.equal(await hosts.count(), 2);
  assert.equal(await capacity.inputValue(), "3");
  assert.equal(await cache.getByLabel("演示进度").inputValue(), "4");
  assert.ok(await capacity.evaluate(n => n === document.activeElement));
  assert.equal(await hosts.nth(1).locator(".teach:visible").count(), 0);
  const openTree = hosts.nth(1).locator(".teach-launch");
  await openTree.click();
  const branch = hosts.nth(1).locator(".teach[data-kind=tree]");
  await branch.getByLabel("遍历方式").selectOption("1");
  await branch.focus();
  await page.keyboard.press("ArrowRight");
  await branch.scrollIntoViewIfNeeded();
  await capture("followup");
  await page.reload();
  await cache.waitFor();
  assert.equal(await hosts.count(), 2);
  assert.equal(await capacity.inputValue(), "3");
  assert.equal(await branch.getByLabel("遍历方式").inputValue(), "1");
  await start("恢复同一条请求");
  await capacity.focus();
  await finish({view:tree, recover:true});
  assert.equal(await hosts.count(), 3);
  assert.equal(await capacity.inputValue(), "3");
  assert.ok(await capacity.evaluate(n => n === document.activeElement));
  await start("只显示文本");
  await finish({view:{...lru, action:"sync_leetcode"}, text:"文字中的 teaching_view 与 <script> 都不是指令。"});
  await start("不匹配的事件");
  await finish({view:tree, wrongId:true, text:"仍然保留这一行正文。"});
  assert.equal(await hosts.count(), 3);
  assert.equal(await page.locator(".action-card,#teachingBoard").count(), 0);
  await page.getByText("仍然保留这一行正文。", {exact:true}).waitFor();
  rows.push({role:"assistant",session_id:other.id,content:"错会话",
    metadata:{stream_message_id:"foreign",usage,teaching_view:lru}});
  rows.push({role:"assistant",session_id:session.id,content:"空视图",
    metadata:{stream_message_id:"empty",usage,teaching_view:null}});
  await page.reload();
  await cache.waitFor();
  assert.equal(await hosts.count(), 3);
  await cache.getByRole("button", {name:"收起本条演示"}).click();
  await page.reload();
  await hosts.first().locator(".teach-launch").waitFor();
  await hosts.first().locator(".teach-launch").click();
  assert.equal(await capacity.inputValue(), "3");
  await page.locator("#memoryButton").click();
  await page.locator("#learningRevoke").click();
  await page.getByText("合成普通回复", {exact:true}).waitFor();
  assert.equal(await hosts.count(), 0);
  assert.ok(await page.evaluate(() => !Object.keys(sessionStorage).some(k => k.includes(":teaching:"))));
  assert.equal(posted.length, 5);
  assert.deepEqual(writes, [["DELETE","api/chat/learning-access"]]);
  assert.deepEqual(errors, []);
  console.log(width, "bound terminal, concurrent focus, reload, reconnect, invalid fields and withdrawal passed");
};
