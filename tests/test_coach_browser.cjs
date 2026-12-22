// Run with Node and an installed Playwright module. All requests stay in this fixture.
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require(process.argv[2] || "playwright");
const root = path.resolve(__dirname, "..");
const origin = "https://if-coach.invalid";
const assets = new Set(["pages/ai-assistant.html", "assets/time-utils.js", "assets/ai-page-context.js",
  "assets/ai-assistant.js", "assets/ai-assistant.css", "assets/icons/icon-192.png"]);
const cache = new Map();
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
  const privateChat = {id: "coach_private", title: "私有复盘甲"};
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
    if (name === "api/chat/memories") return json({items: []});
    if (name === "api/chat/learning-access") {
      if (req.method() === "DELETE") enabled = false;
      return json({available: true, enabled, pending: 0});
    }
    if (name === "api/chat/sessions") return json({items: enabled ? [privateChat, regular] : [regular]});
    for (const session of [privateChat, regular]) {
      const base = "api/chat/sessions/" + session.id;
      if (name === base + "/messages") return json({session, items: [
        {role: "assistant", content: session === privateChat ? "合成私有回复" : "合成普通回复"}
      ]});
      if (name === base + "/actions") return json({proposals: true, items: [], receipts: [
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
    await page.getByText("合成私有回复", {exact: true}).waitFor();
    return page;
  }
  try {
    const first = await open(), second = await open();
    await first.locator("#messageInput").fill("旧草稿");
    await second.locator("#memoryButton").click();
    await second.locator("#learningRevoke").click();
    await second.getByText("合成普通回复", {exact: true}).waitFor();
    await first.getByText("合成私有回复", {exact: true}).waitFor({state: "detached"});
    assert.equal(await first.locator("#messageInput").inputValue(), "");
    assert.ok(!(await first.locator("body").textContent()).includes("私有复盘甲"));
    await first.getByText("合成普通回复", {exact: true}).waitFor();
    await first.getByRole("button", {name: "核对结果"}).click();
    await first.getByText("回执已核实", {exact: false}).waitFor();
    await first.locator("#messageInput").fill("上个账号的草稿");
    user = "sample_two";
    await first.evaluate(() => window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true})));
    await first.getByText("合成普通回复", {exact: true}).waitFor({state: "detached"});
    assert.equal(await first.locator("#messageInput").inputValue(), "");
    assert.deepEqual(writes, [["DELETE", "api/chat/learning-access"]]);
    assert.deepEqual(errors, []);
    console.log(width, "cross-tab revoke, account transition and read-only receipt passed");
  } finally {await ctx.close();}
}
(async () => {
  const browser = await chromium.launch({channel: "chrome", headless: true});
  try {for (const width of [1280, 390]) await verify(browser, width);}
  finally {await browser.close();}
})().catch(err => {console.error(err); process.exitCode = 1;});
