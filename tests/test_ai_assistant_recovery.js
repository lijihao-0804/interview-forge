/* Exercise the production form handlers and ReadableStream reader without a provider or a browser dependency. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");

const source = fs.readFileSync(path.join(__dirname, "../assets/ai-assistant.js"), "utf8");
const url = "https://forge.test/pages/ai-assistant.html";
const encode = new TextEncoder();
const originalContext = { title: "LRU 题解", path: "/books/lru.html" };
const json = (payload, status = 200) => Response.json(payload, { status });
const stream = (body) => new Response(body, { headers: { "Content-Type": "text/event-stream" } });
const event = (name, payload) => "event: " + name + "\r\ndata: " + JSON.stringify(payload) + "\r\n\r\n";
const noRecord = () => json({ error_category: "chat_request_not_found" }, 404);

class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.listeners = {};
    this.dataset = {};
    this.classes = new Set();
    this.classList = {
      add: (name) => this.classes.add(name),
      remove: (name) => this.classes.delete(name),
      toggle: (name, on) => on ? this.classes.add(name) : this.classes.delete(name),
    };
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.scrollHeight = this.scrollTop = this.clientHeight = 0;
  }
  set className(value) { this.classes = new Set(value.split(/\s+/)); }
  set textContent(value) { this.text = String(value); this.children = []; }
  get textContent() { return this.text || ""; }
  get childElementCount() { return this.children.length; }
  appendChild(child) { child.parentNode = this; this.children.push(child); return child; }
  remove() {
    if (this.parentNode) this.parentNode.children = this.parentNode.children.filter(item => item !== this);
    this.parentNode = null;
  }
  append(...children) { this.children.push(...children); }
  insertBefore(child, sibling) { this.children.splice(this.children.indexOf(sibling), 0, child); }
  replaceChildren(...children) {
    this.children = children.flatMap((child) => child.tag === "fragment" ? child.children : [child]);
  }
  querySelectorAll(selector) {
    if (selector === "[data-session]") {
      this.sessionButtons = Array.from((this.innerHTML || "").matchAll(/data-session="([^"]+)"/g), match => {
        const item = new Element("button");
        item.getAttribute = key => key === "data-session" ? match[1] : null;
        return item;
      });
      return this.sessionButtons;
    }
    return this.children.flatMap((child) => {
      const match = selector.startsWith(".") ? child.classes.has(selector.slice(1)) : child.tag === selector;
      return (match ? [child] : []).concat(child.querySelectorAll(selector));
    });
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  setAttribute(name, value) { this[name] = value; }
  focus() {}
  showModal() { this.open = true; }
  close() { this.open = false; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  dispatch(type, detail = {}) {
    return Promise.all((this.listeners[type] || []).map((fn) => fn({ preventDefault() {}, ...detail })));
  }
}

function storage() {
  const entries = new Map();
  return {
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: (key) => entries.delete(key),
  };
}

function backend() {
  return {
    username: "alice", sessions: ["s1"], posts: [], lookups: [], rows: [], actions: [],
    lookup() { return noRecord(); },
    post() { throw new Error("transport disconnected"); },
    async fetch(resource, options = {}) {
      if (resource === "/api/me") return json({ username: this.username });
      if (resource === "/api/chat/sessions") {
        if (options.method === "POST") { this.sessions.unshift("s2"); return json({ id: "s2", title: "s2" }); }
        return json({ items: this.sessions.map((id) => ({ id, title: id })) });
      }
      const [, session, route] = resource.match(/^\/api\/chat\/sessions\/(\w+)\/(.+)$/) || [];
      if (route === "messages") return json({ session: { id: session, title: session }, items: this.rows });
      if (route === "actions?status=pending") return json({ items: this.actions });
      if (route === "actions?status=pending&receipts=1") return json({ items: this.actions, proposals: !this.legacy });
      if (route && route.startsWith("requests/")) {
        this.lookups.push({ session, key: route.slice(9), user: this.username, method: options.method });
        return this.lookup();
      }
      assert.equal(route, "stream", "unexpected request " + resource);
      this.posts.push({ session, body: options.body, signal: options.signal });
      return this.post(JSON.parse(options.body), options.signal);
    },
  };
}

async function until(condition, label) {
  for (let i = 0; i < 100; i++) {
    if (condition()) return;
    await new Promise((resolve) => setImmediate(resolve));
  }
  assert.fail(label);
}

function deferred() {
  let resolve, reject;
  const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
  return { promise, resolve, reject };
}

function start(server, tab = storage(), local = storage(), embedded = false, practicePage = null) {
  const nodes = new Map();
  function get(id) {
    if (!nodes.has(id)) nodes.set(id, new Element(id));
    return nodes.get(id);
  }
  const document = {
    body: new Element("body"), getElementById: get,
    createElement: (tag) => new Element(tag), createDocumentFragment: () => new Element("fragment"),
  };
  const polls = new Set();
  const window = Object.assign(new Element("window"), {
    location: new URL(url + (embedded ? "?embedded=1" : "")), crypto: webcrypto,
    InterviewForgeAI: { getPageContext: () => originalContext },
    setTimeout(callback, ms) {
      if (ms < 1000) return setTimeout(callback, ms);
      polls.add(callback);
      return callback;
    },
    clearTimeout(timer) { if (!polls.delete(timer)) clearTimeout(timer); },
    requestAnimationFrame: (callback) => setTimeout(callback, 0),
  });
  window.parent = embedded ? { postMessage(msg) {
    window.dispatch("message", { source: window.parent, origin: window.location.origin, data: {
      type: "interviewforge:page-context", request_id: msg.request_id, context: window.InterviewForgeAI.getPageContext(),
    } });
  } } : window;
  if (practicePage) Object.assign(window.parent, {
    document: practicePage, location: new URL("/books/ai-exam/acm-playground.html", url),
  });
  vm.runInNewContext(source, { window, document, location: window.location, URLSearchParams, AbortController,
    sessionStorage: tab, localStorage: local, fetch: server.fetch.bind(server), performance, TextDecoder });
  return {
    get, tab, local, window,
    nextPoll() {
      assert.equal(polls.size, 1, "one status poll is scheduled");
      const [callback] = polls;
      polls.delete(callback);
      callback();
    },
    submit(text) { get("messageInput").value = text; return get("composer").dispatch("submit"); },
    click(id) { return get(id).dispatch("click"); },
    ready() { return until(() => get("status").textContent === "已连接", "chat ready"); },
    bubbles() { return get("messages").querySelectorAll(".bubble").map((node) => node.innerHTML); },
  };
}

async function boot(server, tab = storage(), local = storage(), embedded = false, practicePage = null) {
  const ui = start(server, tab, local, embedded, practicePage);
  await until(() => ["已连接", "等待重试", "等待核对", "原请求仍在处理…"].includes(ui.get("status").textContent), "open chat");
  return ui;
}

async function lostDoneAndNewTurn() {
  const server = backend(), ui = await boot(server);
  const sources = [{ title: "旧题解", url: "/books/lru.html" },
    { title: "链表", url: "/books/list.html", body_match: "双向-链表" }];
  server.post = ({ message }) => {
    server.rows = [{ role: "user", content: message }, { role: "assistant", content: "已保存",
      metadata: { stream_message_id: "original", library_sources: sources } }];
    server.actions = [{ action_id: "same-action", display_name: "待确认" }];
    server.lookup = () => json({ status: "completed", message_id: "original" });
    // A final frame missing its blank line is not a terminal receipt.
    return stream(event("message.start", {}) + event("message.delta", { delta: "局部" }) +
      'event: message.done\ndata: {"message_id":"original"}\n');
  };
  await ui.submit("一道题");
  assert.deepEqual(ui.bubbles(), ["一道题", "<p>已保存</p>"]);
  assert.equal(ui.get("messages").querySelectorAll(".action-card").length, 1);
  assert.equal(ui.get("messages").querySelector("a").href, "/books/lru.html");
  assert.equal(ui.get("messages").querySelector("ol").querySelectorAll("a")[1].href,
    "/books/list.html#:~:text=" + encodeURIComponent("双向") + "%2D" + encodeURIComponent("链表"));
  assert.equal(server.posts.length, 1);
  assert.equal(server.lookups[0].key, JSON.parse(server.posts[0].body).client_request_id);
  await ui.submit("一道题");
  assert.notEqual(JSON.parse(server.posts[1].body).client_request_id, server.lookups[0].key);
}

async function frozenRetryAndReader() {
  const server = backend(), ui = await boot(server, storage(), storage(), true);
  await ui.submit("原问题");
  assert.equal(ui.get("retryTurn").hidden, false);
  assert.equal(ui.get("messageInput").value, "原问题");
  ui.window.InterviewForgeAI.getPageContext = () => ({ path: "/books/new.html" });
  server.post = () => {
    const text = ": heartbeat\r\n\r\n" + event("message.start", {}) +
      'event: message.delta\r\ndata: {\r\ndata: "delta":"答案"}\r\n\r\n' + event("message.done", { message_id: "m" });
    return stream(new ReadableStream({ start(controller) {
      for (const byte of encode.encode(text)) controller.enqueue(Uint8Array.of(byte));
      // A proxy can keep the HTTP connection open after the terminal event.
    } }));
  };
  await ui.click("retryTurn");
  await ui.ready();
  assert.equal(server.posts[0].body, server.posts[1].body);
  assert.deepEqual(JSON.parse(server.posts[1].body).page_context, originalContext);
  assert.deepEqual(ui.bubbles(), ["原问题", "<p>答案</p>"]);
  assert.equal(server.lookups.length, 1);
}

async function reloadAndIsolation() {
  const server = backend(), old = await boot(server);
  await old.click("newSession");
  await until(() => old.get("chatTitle").textContent === "s2", "select new session");
  await old.submit("仅限本账户");
  const key = JSON.parse(server.posts[0].body).client_request_id;
  server.sessions = ["s1", "s2"]; // The saved session is no longer first in the list.
  server.lookup = () => { throw new Error("offline"); };
  const embedded = await boot(server, old.tab, old.local, true);
  assert.equal(embedded.get("retryTurn").textContent, "检查状态");
  server.username = "bob";
  const checks = server.lookups.length;
  const other = await boot(server, old.tab, old.local);
  assert.equal(other.get("chatTitle").textContent, "s1");
  assert.equal(other.get("messageInput").value, "");
  assert.equal(server.lookups.length, checks);
  server.username = "alice";
  let poll = 0;
  server.lookup = () => {
    if (poll++ === 0) return json({ status: "in_progress" });
    server.rows = [{ role: "user", content: "仅限本账户" }, { role: "assistant", content: "历史答案" }];
    return json({ status: "completed", message_id: "m" });
  };
  await embedded.window.dispatch("online");
  await until(() => embedded.get("status").textContent === "原请求仍在处理…", "active receipt");
  embedded.nextPoll();
  await embedded.ready();
  assert.equal(server.posts.length, 1);
  assert.ok(server.lookups.every((x) => x.session === "s2" && x.key === key && x.user === "alice"));
  assert.deepEqual(embedded.bubbles(), ["仅限本账户", "<p>历史答案</p>"]);
}

async function optInAndRevokeCoachAccess() {
  const server = backend(), fetchNormally = server.fetch.bind(server);
  server.sessions = ["coach_private", "s1"];
  const requests = [];
  let enabled = false, pending = 0;
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/memories") return json({ items: [] });
    if (path !== "/api/chat/learning-access") return fetchNormally(path, options);
    const method = options.method || "GET";
    requests.push(method);
    if (method !== "GET") assert.equal(options.body, "{}");
    if (method === "POST") enabled = true;
    if (method === "DELETE") {
      pending = enabled ? 1 : 0;
      enabled = false;
      server.sessions = ["s1"];
    }
    return json({ available: true, enabled, pending });
  };
  const ui = await boot(server);
  await ui.click("memoryButton");
  assert.equal(ui.get("learningGrant").hidden, false);
  assert.equal(ui.get("learningRevoke").hidden, true);
  await ui.click("learningGrant");
  assert.equal(ui.get("learningRevoke").hidden, false);
  await ui.click("learningRevoke");
  assert.equal(ui.get("chatTitle").textContent, "s1");
  assert.match(ui.get("learningState").textContent, /正在重试/);
  await ui.click("learningRevoke");
  assert.equal(ui.get("learningRevoke").hidden, true);
  assert.deepEqual(requests, ["GET", "POST", "DELETE", "DELETE"]);
  assert.equal(server.posts.length, 0);
}

async function withdrawalRacesWithCompletion() {
  for (const first of [0, 1]) {
    const server = backend(), normal = server.fetch.bind(server);
    server.sessions = ["coach_private"];
    server.rows = [{role:"assistant", content:"已撤销的回复"}];
    server.actions = [{action_id:"a1", display_name:"待确认"}];
    const pending = [];
    let finish, intercept = false;
    server.fetch = (path, options) => intercept && path === "/api/chat/sessions"
      ? new Promise(resolve => pending.push(resolve)) : normal(path, options);
    server.post = () => new Promise(resolve => {finish = resolve;});
    const ui = await boot(server);
    const sent = ui.submit("继续");
    await until(() => finish, "pending chat");
    intercept = true;
    const complete = () => finish(stream(event("message.start", {}) + event("message.delta", {delta:"旧终稿"}) + event("message.done", {})));
    if (first) {
      complete();
      await until(() => pending.length === 1, "completion list in flight");
    }
    const revoke = ui.window.dispatch("storage", {key:"forge-ai:access-change"});
    await until(() => pending.length === first + 1, "withdrawal list in flight");
    assert.equal(ui.get("messages").querySelector(".action-card"),null);
    assert.deepEqual(ui.bubbles(), []);
    if (!first) complete();
    pending[first](json({items:[]}));
    if (first) pending[0](json({items:[{id:"coach_private",title:"已停用"}]}));
    await Promise.all([sent, revoke]);
    assert.deepEqual(ui.bubbles(), []);
    assert.equal(ui.get("messages").querySelector(".action-card"), null);
    assert.equal(ui.get("send").disabled, true);
    assert.equal(ui.get("coachCommands").hidden, true);
  }
}

async function deliveryBoundaries() {
  const server = backend(), normal = server.fetch.bind(server);
  let offline = false;
  server.fetch = (p, opt) => offline && p === "/api/me" ? json({},503) : normal(p,opt);
  const ui = await boot(server, storage(), storage(), true);
  let pendingContext;
  const answer = ui.window.parent.postMessage;
  ui.window.parent.postMessage = msg => { pendingContext = msg; };
  const first = ui.submit("等待父页面");
  assert.deepEqual(ui.bubbles(), ["等待父页面"]);
  await ui.get("composer").dispatch("submit");
  await ui.click("stop");
  assert.equal(ui.get("messageInput").value, "等待父页面");
  assert.deepEqual(ui.bubbles(), []);
  ui.window.parent.postMessage = answer;
  answer(pendingContext);
  await first;
  offline = true;
  await ui.submit("登录网络中断");
  assert.match(ui.get("error").textContent,/未发送/);
  assert.equal(ui.get("messageInput").value,"登录网络中断");
  assert.deepEqual([server.posts.length, server.lookups.length, ui.bubbles().length],[0,0,0]);
  offline = false;
  const start = event("message.start",{message_id:"m1"});
  server.post = () => stream(event("tool.start",{call_id:"t",name:"get_problem"}) + start + event("message.delta",{delta:"先"}) + start +
    event("message.delta",{delta:"看"}) + event("message.done",{message_id:"m1"}) + start);
  await ui.submit("原文");
  assert.deepEqual(ui.bubbles(),["原文","<p>先看</p>"]);
  for (const malformed of [event("message.done",{}),start+event("message.start",{message_id:"other"}),
      start+event("message.done",{message_id:"other"}), start+event("message.done",{session_id:"other"})]) {
    server.post = () => stream(malformed);
    server.lookup = () => {
      server.rows = [{role:"user",content:"相同内容"},{role:"assistant",content:"以历史为准"}];
      return json({status:"completed"});
    };
    await ui.submit("相同内容");
    assert.deepEqual(ui.bubbles(),["相同内容","<p>以历史为准</p>"]);
  }
  assert.equal(server.lookups.length,4);
  assert.equal(server.posts.length,5);
  assert.equal(new Set(server.posts.map(x => JSON.parse(x.body).client_request_id)).size,5);
  // An access denial is not chat_request_not_found. The server may still
  // list the session. Wait for a manual check instead of looping or retrying.
  server.post = () => { throw new Error("disconnected"); };
  server.lookup = () => json({}, 403);
  await ui.submit("失效的请求");
  assert.deepEqual(ui.bubbles(), []);
  assert.equal(ui.get("status").textContent, "等待核对");
  await ui.window.dispatch("online");
  assert.equal(server.lookups.length,5);
  server.lookup = () => json({status:"completed"});
  await ui.click("retryTurn");
  await ui.ready();
  assert.equal(server.lookups.length,6);
  assert.equal(server.posts.length,6);
}

async function stopBeforeDispatchAndAttention() {
  const server = backend(), normal = server.fetch.bind(server);
  let hold=false, release;
  server.sessions=["coach_1"];
  server.fetch=(p,opt)=>hold && p==="/api/me" ? new Promise(resolve=>release=()=>resolve(normal(p,opt))) : normal(p,opt);
  const ui=await boot(server);
  hold=true;
  const req=ui.submit("解释LRU");
  await until(()=>release,"account preflight");
  assert.deepEqual(ui.bubbles(),["解释LRU"]);
  assert.equal(server.posts.length,0);
  await ui.click("stop");
  assert.equal(ui.get("messageInput").disabled,false);
  assert.equal(ui.get("messageInput").value,"解释LRU");
  hold=false; release(); await req;
  assert.deepEqual([server.posts.length,server.lookups.length,ui.bubbles().length],[0,0,0]);
  server.lookup=()=>json({status:"in_progress",error_category:"coach_needs_attention"});
  await ui.submit("再问一次");
  assert.match(ui.get("error").textContent,/人工核对.*额度暂时保留/);
  assert.equal(ui.get("retryTurn").textContent,"检查状态");
  await ui.click("retryTurn");
  await until(()=>server.lookups.length===2,"manual status lookup");
  assert.equal(server.posts.length,1);
  assert.equal(ui.get("messageInput").disabled,true);
}

async function emptyCoachResponseNeedsAReceipt() {
  for (const delta of ["", "\u200b", "\ufeff", "\u2060", "\u2800", " **\u034f "]) {
    const server = backend();
    server.sessions = ["coach_empty"];
    const ui = await boot(server);
    server.post = () => stream(event("message.start", { message_id: "e" }) +
      event("message.delta", { delta }) +
      event("message.done", { message_id: "e", usage: { backend: "agenthub" } }));
    server.lookup = () => json({ status: "interrupted", error_category: "coach_empty" });
    await ui.submit("说明一下缓存");
    assert.deepEqual([server.posts.length, server.lookups.length, ui.bubbles().length], [1, 1, 0]);
    assert.ok(ui.get("retryTurn").hidden);
    assert.match(ui.get("error").textContent, /未收到有效正文，额度已退回/);
  }
}

async function disconnectedPreviewIsNotAReceipt() {
  for (const withCard of [false, true]) {
    const server = backend(), ui = await boot(server);
    server.lookup = () => json({}, 503);
    server.post = () => stream(event("message.start", {message_id:"draft"}) +
      event("message.delta", {delta:"未确认的解释"}) +
      (withCard ? event("tool.confirmation_required", {action_id:"local", message:"待确认"}) : ""));
    await ui.submit("请核实");
    assert.equal(ui.get("status").textContent, "等待核对");
    assert.equal(ui.get("messages").querySelectorAll(".action-card").length, Number(withCard));
    assert.equal(ui.bubbles().length, 1, "no provisional assistant bubble while offline");
    server.lookup = () => json({status:"completed"});
    server.rows = [{role:"user",content:"请核实"},{role:"assistant",content:"已核对"}];
    await ui.click("retryTurn");
    await ui.ready();
    assert.deepEqual(ui.bubbles(), ["请核实", "<p>已核对</p>"]);
    assert.equal(server.posts.length, 1);
  }
}

async function coachRecoveryAndCancel() {
  const server = backend();
  server.sessions = ["coach_abc"];
  const ui = await boot(server);
  server.lookup = () => {
    server.rows = [{ role: "user", content: "如何定位缓存键？" }];
    return json({ status: "retryable", resume_only: true });
  };
  await ui.submit("如何定位缓存键？");
  assert.equal(ui.get("retryTurn").textContent, "恢复原请求");
  assert.equal(ui.get("editTurn").hidden, true);
  server.post = () => stream(event("message.start", {}) +
    event("message.delta", { delta: "哈希表" }) + event("message.done", {}));
  await ui.click("retryTurn");
  await ui.ready();
  assert.equal(server.posts[0].body, server.posts[1].body);
  assert.deepEqual(ui.bubbles(), ["如何定位缓存键？", "<p>哈希表</p>"]);
  server.post = () => stream(new ReadableStream({ start(controller) {
    controller.enqueue(encode.encode(event("message.start", {})));
  } }));
  server.lookup = () => json({ status: "interrupted", error_category: "coach_cancelled" });
  const sending = ui.submit("请继续");
  await until(() => server.posts.length === 3, "coach turn started");
  await ui.click("stop");
  await sending;
  const cancel = server.lookups.at(-1);
  assert.equal(cancel.method, "POST");
  assert.equal(cancel.key, JSON.parse(server.posts[2].body).client_request_id + "/cancel");
  assert.match(ui.get("error").textContent, /已停止/);
}

async function stopAndTerminalEffect() {
  const server = backend(), ui = await boot(server);
  server.post = () => stream(new ReadableStream({ start(controller) {
    controller.enqueue(encode.encode(event("message.start", {})));
  } }));
  const pending = ui.submit("停");
  await until(() => server.posts.length === 1, "original stream opened");
  await ui.click("stop");
  await pending;
  assert.ok(server.posts[0].signal.aborted);
  assert.equal(ui.get("retryTurn").hidden, true);
  assert.match(ui.get("error").textContent, /已停止/);
  await boot(server, ui.tab, ui.local);
  assert.equal(server.posts.length, 1);
  assert.equal(server.lookups.length, 1);
  server.post = () => stream(event("message.start", {}) + event("error", { message: "断开" }));
  server.lookup = () => json({ status: "interrupted", message_id: "m" });
  server.rows = [{ role: "user", content: "保存" }];
  server.actions = [{ action_id: "exists" }];
  await ui.submit("保存");
  assert.equal(ui.get("retryTurn").hidden, true);
  assert.ok(ui.get("messages").querySelector(".action-card"));
  assert.match(ui.get("error").textContent, /已保存/);
  assert.equal(server.posts.length, 2);
  server.lookup = () => json({ status: "interrupted", memory_changed: true, action_recorded: true });
  await ui.submit("保存记忆并创建一个待确认操作");
  assert.match(ui.get("error").textContent, /长期记忆已更新/);
  assert.match(ui.get("error").textContent, /待确认的操作/);
  assert.equal(ui.get("retryTurn").hidden, true);
}

async function staleCallbacksAndEdit() {
  const server = backend(), ui = await boot(server);
  let finish;
  server.post = () => new Promise((resolve) => { finish = resolve; });
  const old = ui.submit("旧会话的消息");
  await until(() => finish, "first send admitted");
  await ui.click("newSession");
  await until(() => ui.get("chatTitle").textContent === "s2", "second session selected");
  finish(stream(event("message.start", {}) + event("message.delta", { delta: "过时的结果" })));
  await old;
  assert.deepEqual(ui.bubbles(), []);
  assert.equal(server.lookups.length, 0);
  server.post = () => { throw new Error("offline"); };
  await ui.submit("新会话提问");
  await ui.click("editTurn");
  assert.equal(ui.get("messageInput").disabled, false);
  assert.equal(ui.get("messageInput").value, "新会话提问");
  await ui.submit("修改后的提问");
  assert.notEqual(JSON.parse(server.posts[1].body).client_request_id, JSON.parse(server.posts[2].body).client_request_id);
  assert.equal(server.posts[0].session, "s1");
  assert.equal(server.posts[1].session, "s2");
}

async function accountChangesWithoutFocus() {
  for (const during of [false, true]) {
    const server = backend(), regular = server.fetch;
    let read = false;
    server.fetch = function (path, options) {
      if (path === "/api/chat/memories") {
        if (during) this.username = "bob";
        read = true;
        return json({items:[{id: 7, kind:"goal", display_text:"private memory"}]});
      }
      if (path === "/api/chat/learning-access") return json({enabled:true,available:true});
      return regular.call(this,path,options);
    };
    const ui = await boot(server);
    if (!during) server.username = "bob";
    await ui.click("memoryButton");
    await until(() => read || !ui.get("memoryDialog").open, "memory check");
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(ui.get("memoryList").querySelector(".memory-item-text"), null);
    assert.doesNotMatch(ui.get("learningState").textContent || "", /已授权/);
    assert.equal(ui.get("memoryDialog").open, false);
  }
}

async function privateAttachmentRecovery() {
  for (const field of ["practice_snapshot", "selected_text", "chapter_excerpt"]) {
    const server = backend();
    server.sessions = ["coach_private"];
    server.lookup = () => json({status:"retryable", resume_only:true});
    const page = { getElementById: id => ({value: id === "code-editor" ? "private example" : ""}), querySelector: () => null };
    const ui = await boot(server,storage(),storage(),true,page);
    if (field === "practice_snapshot") {
      ui.get("messageInput").value = "请检查代码"; await ui.get("messageInput").dispatch("input");
      ui.get("attachPractice").checked = true;
    } else ui.window.InterviewForgeAI.getPageContext = () => ({...originalContext,[field]:"private example"});
    await ui.submit("看看");
    assert.match(server.posts[0].body,/private example/);
    const key = JSON.parse(server.posts[0].body).client_request_id;
    ui.window.InterviewForgeAI.getPageContext = () => ({path:"/new"});
    assert.equal(ui.get("attachPractice").checked,false);
    assert.equal(ui.get("retryTurn").hidden,true);
    await ui.click("retryTurn");
    await ui.submit("看看");
    assert.equal(server.posts.length,1);
    assert.match(ui.get("error").textContent,/重新附上|重新选择/);
    if (field === "practice_snapshot") ui.get("attachPractice").checked = true;
    else ui.window.InterviewForgeAI.getPageContext = () => ({...originalContext,[field]:"private example"});
    await ui.submit("看看");
    assert.equal(server.posts.length,2);
    assert.equal(JSON.parse(server.posts[1].body).client_request_id,key);
  }
}

async function editablePracticeReview() {
  const server = backend();
  const fields = { "code-editor": { value: "stale fallback" }, "language-select": { value: "python" },
    "stdin-area": { value: "4" }, "run-status": { textContent: "完成" }, "stdout-area": { textContent: "7" } };
  let reads = 0;
  const page = { getElementById: (id) => fields[id], querySelector: () => ({
    CodeMirror: { getValue: () => { reads++; return "def solve():\n    print(7)"; } },
  }) };
  const ui = await boot(server, storage(), storage(), true, page);
  ui.get("messageInput").value = "这段代码哪里错了？";
  await ui.get("messageInput").dispatch("input");
  const draft = ui.get("messageInput").value;
  assert.equal(draft, "这段代码哪里错了？");
  assert.equal(ui.get("practiceOption").hidden, false);
  assert.equal(ui.get("attachPractice").checked, false);
  assert.equal(server.posts.length, 0);
  ui.get("attachPractice").checked = true;
  server.lookup = () => json({status:"retryable", resume_only:true});
  await ui.submit(draft);
  const body = JSON.parse(server.posts[0].body);
  assert.equal(body.message, draft);
  assert.equal(body.study_mode, "code");
  assert.match(body.practice_snapshot, /def solve\(\):\n    print\(7\)/);
  assert.match(body.practice_snapshot, /当前输入\n4/);
  assert.match(body.practice_snapshot, /输出区\n7/);
  assert.doesNotMatch(body.practice_snapshot, /stale fallback/);
  assert.equal(reads, 1);
  const marker = JSON.parse(ui.tab.getItem("forge-ai:alice:pending:s1"));
  assert.equal(marker.key, body.client_request_id);
  assert.equal(marker.body, undefined);
  assert.doesNotMatch(JSON.stringify(marker), /print|LRU|哪里错了/);
  server.lookup = () => noRecord();
  const recovered = await boot(server, ui.tab, ui.local, true, page);
  assert.equal(recovered.get("attachPractice").checked, false);
  assert.match(recovered.get("error").textContent, /未保存/);
  assert.equal(recovered.get("attachPractice").disabled, false);
  recovered.get("attachPractice").checked = false;
  await recovered.submit("再检查代码");
  const edited = JSON.parse(server.posts[1].body);
  assert.notEqual(edited.client_request_id, body.client_request_id);
  assert.equal(edited.study_mode, "code");
  assert.equal(edited.practice_snapshot, undefined);
  assert.equal(reads, 1);
  server.lookup = () => json({ status: "retryable", resume_only: true });
  const withoutAttachment = await boot(server, ui.tab, ui.local, true, page);
  assert.equal(withoutAttachment.get("attachPractice").checked, false);
  assert.equal(withoutAttachment.get("attachPractice").disabled, false);
  await withoutAttachment.submit("再检查代码");
  assert.equal(server.posts[2].body, server.posts[1].body);
  assert.equal(reads, 1);
}

async function explicitLargeAttachmentOnlyOnce() {
  const server = backend();
  server.post = () => stream(event("message.start", {}) + event("message.delta", { delta: "静态走查" }) +
    event("message.done", { message_id: "m" }));
  let reads = 0;
  const values = { "run-status": "失败", "stdout-area": "x".repeat(9000) + "Traceback: final error" };
  const page = { getElementById: (id) => ({ value: values[id] || "" }), querySelector: () => ({
    CodeMirror: { getValue: () => { reads++; return "def snippet():\n" + "y".repeat(9000); } },
  }) };
  const ui = await boot(server, storage(), storage(), true, page);
  ui.get("messageInput").value = "请检查代码"; await ui.get("messageInput").dispatch("input");
  await ui.submit("未附上代码");
  assert.equal(reads, 0);
  assert.equal(JSON.parse(server.posts[0].body).practice_snapshot, undefined);
  ui.get("attachPractice").checked = true;
  await ui.submit("解释失败");
  const snapshot = JSON.parse(server.posts[1].body).practice_snapshot;
  assert.ok(snapshot.length <= 8000);
  assert.match(snapshot, /def snippet/);
  assert.match(snapshot, /已截断/);
  assert.match(snapshot, /Traceback: final error/);
  assert.equal(ui.get("attachPractice").checked, false);
  await ui.submit("再说明一下");
  assert.equal(reads, 1);
  assert.equal(JSON.parse(server.posts[2].body).practice_snapshot, undefined);
}

async function withdrawalRacesWithNewSession() {
  for (const createFirst of [true, false]) {
    const server = backend(), normal = server.fetch.bind(server);
    server.sessions = ["coach_private"];
    server.rows = [{role:"assistant",content:"旧记录"}];
    server.actions = [{action_id:"a1", display_name:"待确认"}];
    let created, refreshed;
    server.fetch = (path, options = {}) => {
      if (path === "/api/chat/sessions" && options.method === "POST")
        return new Promise(resolve => {created = resolve;});
      if (path === "/api/chat/sessions" && created)
        return new Promise(resolve => {refreshed = resolve;});
      return normal(path, options);
    };
    const ui = await boot(server);
    await ui.click("newSession");
    await until(() => created, "creation in flight");
    await ui.get("sessionList").sessionButtons[0].dispatch("click");
    const revoke = ui.window.dispatch("storage", {key:"forge-ai:access-change"});
    await until(() => refreshed, "withdrawal in flight");
    server.actions = [];
    server.rows = [];
    const next = {id:"coach_new", title:"coach_new"};
    if (createFirst) {
      created(json(next));
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(ui.get("messages").querySelector(".action-card"),null);
    }
    refreshed(json({items:[next]}));
    await revoke;
    if (!createFirst) created(json(next));
    await until(() => !ui.get("newSession").disabled, "new session settled");
    assert.equal(ui.get("chatTitle").textContent, "coach_new");
    assert.deepEqual(ui.bubbles(), []);
    assert.equal(ui.get("messages").querySelector(".action-card"), null);
    assert.ok(!ui.get("sessionList").innerHTML.includes("coach_private"));
  }
}

async function doubleClickCreatesOneSession() {
  const server = backend();
  const fetchNormally = server.fetch.bind(server);
  const creates = [];
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      return new Promise((resolve) => creates.push(resolve));
    }
    return fetchNormally(path, options);
  };
  const ui = await boot(server);
  await Promise.all([ui.click("newSession"), ui.click("newSession")]);
  await until(() => creates.length > 0, "create request started");
  assert.equal(creates.length, 1, "rapid clicks must create only one new session");
  creates[0](json({ id: "s2", title: "s2" }));
  await until(() => ui.get("chatTitle").textContent === "s2", "created session selected");
}

async function initialLoadingOrdersHistoryAndNew() {
  const server = backend(), regular = server.fetch.bind(server);
  const listGate = deferred(), messagesGate = deferred();
  let creates = 0, messagesStarted = false;
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      creates++;
      return json({ id: "s2", title: "s2" });
    }
    if (path === "/api/chat/sessions") {
      return listGate.promise.then(() => json({ items: [{ id: "s1", title: "s1" }] }));
    }
    if (path === "/api/chat/sessions/s1/messages") {
      messagesStarted = true;
      return messagesGate.promise.then(() => json({
        session: { id: "s1", title: "s1" },
        items: [{ role: "assistant", content: "历史回复", session_id: "s1" }],
      }));
    }
    return regular(path, options);
  };
  const ui = start(server);
  assert.equal(ui.get("newSession").disabled, true);
  assert.equal(ui.get("quickNew").disabled, true);
  assert.equal(ui.get("messageInput").disabled, true);
  assert.equal(ui.get("messages").querySelectorAll(".message").length, 0);
  let loading = ui.get("messages").querySelectorAll(".chat-loading");
  assert.equal(loading.length, 1);
  assert.match(loading[0].children.map((node) => node.textContent).join(" "), /正在加载历史对话/);
  await ui.click("newSession");
  await ui.click("newSession");
  await ui.click("quickNew");
  assert.equal(creates, 0, "loading history must not create a session");

  listGate.resolve(json({ items: [{ id: "s1", title: "s1" }] }));
  await until(() => messagesStarted, "history messages requested");
  assert.equal(ui.get("newSession").disabled, true);
  loading = ui.get("messages").querySelectorAll(".chat-loading");
  assert.equal(loading.length, 1);
  assert.match(loading[0].children.map((node) => node.textContent).join(" "), /正在加载对话/);
  await ui.click("newSession");
  await ui.click("newSession");
  await ui.click("quickNew");
  assert.equal(creates, 0, "selecting history must not create a session");

  messagesGate.resolve(json({
    session: { id: "s1", title: "s1" },
    items: [{ role: "assistant", content: "历史回复", session_id: "s1" }],
  }));
  await ui.ready();
  assert.equal(ui.get("chatTitle").textContent, "s1");
  assert.deepEqual(ui.bubbles(), ["<p>历史回复</p>"]);
  assert.equal(ui.get("messages").querySelectorAll(".chat-loading").length, 0);
  assert.equal(ui.get("newSession").disabled, false);
  assert.equal(ui.get("quickNew").disabled, false);

  await ui.click("newSession");
  await until(() => ui.get("chatTitle").textContent === "s2" && !ui.get("newSession").disabled, "baseline new session");
  assert.equal(creates, 1);
  assert.ok(ui.get("sessionList").innerHTML.includes('data-session="s2"'));
}

async function newSessionSingleFlightAndRecovery() {
  const server = backend(), regular = server.fetch.bind(server);
  const creates = [];
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      const gate = deferred();
      creates.push(gate);
      return gate.promise;
    }
    return regular(path, options);
  };
  const ui = await boot(server);
  await ui.click("newSession");
  await until(() => creates.length === 1, "create request started");
  assert.equal(ui.get("newSession").disabled, true);
  assert.equal(ui.get("quickNew").disabled, true);
  await ui.click("newSession");
  await ui.click("newSession");
  await ui.click("quickNew");
  assert.equal(creates.length, 1, "overlapping clicks must keep one create request");
  creates[0].resolve(json({ id: "s2", title: "s2" }));
  await until(() => ui.get("chatTitle").textContent === "s2" && !ui.get("newSession").disabled, "first create settled");
  assert.equal(creates.length, 1);

  await ui.click("newSession");
  await until(() => creates.length === 2, "second create request started");
  assert.equal(ui.get("newSession").disabled, true);
  creates[1].resolve(json({ id: "s3", title: "s3" }));
  await until(() => ui.get("chatTitle").textContent === "s3" && !ui.get("newSession").disabled, "second create settled");
  assert.equal(creates.length, 2);

  for (const mode of ["http", "network"]) {
    const failing = backend(), normal = failing.fetch.bind(failing);
    let attempts = 0, fail = true;
    failing.fetch = function (path, options = {}) {
      if (path === "/api/chat/sessions" && options.method === "POST") {
        attempts++;
        if (!fail) return json({ id: "s2", title: "s2" });
        if (mode === "http") return json({ error: "创建会话失败" }, 503);
        return Promise.reject(new TypeError("offline create"));
      }
      return normal(path, options);
    };
    const page = await boot(failing);
    await page.click("newSession");
    await until(() => page.get("error").textContent === (mode === "http" ? "创建会话失败" : "offline create"),
      "create failure shown: " + mode);
    assert.equal(page.get("newSession").disabled, false);
    assert.equal(page.get("quickNew").disabled, false);
    assert.equal(page.get("chatTitle").textContent, "s1");
    assert.equal(page.get("messages").querySelectorAll(".message").length, 0);
    assert.ok(!page.get("sessionList").innerHTML.includes('data-session="s2"'));
    fail = false;
    await page.click("newSession");
    await until(() => page.get("chatTitle").textContent === "s2" && !page.get("newSession").disabled,
      "retry after create failure: " + mode);
    assert.equal(attempts, 2);
  }
}

async function emptyHistoryCreatesOneLoadingSession() {
  const server = backend(), regular = server.fetch.bind(server);
  const createGate = deferred();
  let creates = 0, messageReads = 0;
  server.sessions = [];
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      creates++;
      return createGate.promise;
    }
    if (path === "/api/chat/sessions/s2/messages") messageReads++;
    return regular(path, options);
  };
  const ui = start(server);
  await until(() => creates === 1, "automatic create started");
  assert.equal(ui.get("newSession").disabled, true);
  assert.equal(ui.get("quickNew").disabled, true);
  const loading = ui.get("messages").querySelectorAll(".chat-loading");
  assert.equal(loading.length, 1);
  assert.match(loading[0].children.map((node) => node.textContent).join(" "), /正在新建对话/);
  await ui.click("newSession");
  await ui.click("quickNew");
  assert.equal(creates, 1, "initial create must remain single-flight");
  createGate.resolve(json({ id: "s2", title: "s2" }));
  await ui.ready();
  assert.equal(ui.get("chatTitle").textContent, "s2");
  assert.equal(ui.get("messages").childElementCount, 0);
  assert.equal(ui.get("newSession").disabled, false);
  assert.equal(ui.get("quickNew").disabled, false);
  assert.equal(creates, 1);
  assert.equal(messageReads, 1);

  const failing = backend(), normal = failing.fetch.bind(failing);
  let attempts = 0, fail = true;
  failing.sessions = [];
  failing.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      attempts++;
      if (fail) return json({ error: "创建会话失败" }, 503);
      return json({ id: "s2", title: "s2" });
    }
    return normal(path, options);
  };
  const page = start(failing);
  await until(() => page.get("status").textContent === "暂时无法连接", "automatic create failed");
  assert.equal(attempts, 1);
  assert.equal(page.get("error").textContent, "创建会话失败");
  assert.equal(page.get("newSession").disabled, true);
  assert.equal(page.get("quickNew").disabled, true);
  assert.equal(page.get("retryConnection").hidden, false);
  assert.match(page.get("messages").querySelectorAll(".chat-loading")[0].children
    .map((node) => node.textContent).join(" "), /暂时无法读取历史对话/);
  fail = false;
  await page.click("retryConnection");
  await page.ready();
  assert.equal(page.get("chatTitle").textContent, "s2");
  assert.equal(attempts, 2);
  assert.equal(page.get("newSession").disabled, false);
}

async function overlappingListRefreshKeepsCreatedSession() {
  const server = backend(), regular = server.fetch.bind(server);
  let createResolve, holdList = false, listResolve;
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      return new Promise((resolve) => { createResolve = resolve; });
    }
    if (path === "/api/chat/sessions" && holdList) {
      return new Promise((resolve) => { listResolve = () => resolve(json({ items: [{ id: "s1", title: "s1" }] })); });
    }
    return regular(path, options);
  };
  const ui = await boot(server);
  await ui.click("newSession");
  await until(() => !!createResolve, "create request started");
  holdList = true;
  const refresh = ui.window.dispatch("focus");
  await until(() => !!listResolve, "overlapping session list refresh started");
  createResolve(json({ id: "s2", title: "s2" }));
  await until(() => ui.get("chatTitle").textContent === "s2" && !ui.get("newSession").disabled, "created session selected");
  listResolve();
  await refresh;
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(ui.get("chatTitle").textContent, "s2");
  assert.ok(ui.get("sessionList").innerHTML.includes('data-session="s2"'));
  assert.equal(ui.get("sessionList").innerHTML.includes('data-session="s2" aria-current="true"'), true);
}

async function newSessionAbortsOnAccountChange() {
  const server = backend(), regular = server.fetch.bind(server);
  let settle, aborted = false;
  server.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      return new Promise((resolve, reject) => {
        settle = { resolve, reject };
        options.signal.addEventListener("abort", () => {
          aborted = true;
          reject(Object.assign(new Error("aborted"), { name: "AbortError" }));
        });
      });
    }
    return regular(path, options);
  };
  const ui = await boot(server);
  await ui.click("newSession");
  await until(() => !!settle, "create request started");
  assert.equal(ui.get("newSession").disabled, true);
  await ui.window.dispatch("storage", {
    key: "forge.auth.snapshot.v1",
    newValue: JSON.stringify({ user: null }),
  });
  assert.equal(aborted, true);
  assert.equal(ui.get("newSession").disabled, true);
  assert.equal(ui.get("quickNew").disabled, true);
  assert.equal(ui.get("messageInput").disabled, true);
  assert.equal(ui.get("chatTitle").textContent, "学习助手");
  assert.equal(ui.get("messages").childElementCount, 0);
  assert.equal(ui.get("error").textContent, "");
  assert.ok(!ui.get("sessionList").innerHTML.includes('data-session="s2"'));
  settle.resolve(json({ id: "s2", title: "s2" }));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(ui.get("chatTitle").textContent, "学习助手");
  assert.ok(!ui.get("sessionList").innerHTML.includes('data-session="s2"'));

  const other = backend(), otherRegular = other.fetch.bind(other);
  let postResolve, followUps = 0;
  other.fetch = function (path, options = {}) {
    if (path === "/api/chat/sessions" && options.method === "POST") {
      return new Promise((resolve) => { postResolve = resolve; });
    }
    if (path.startsWith("/api/chat/sessions/s2/")) followUps++;
    return otherRegular(path, options);
  };
  const second = await boot(other);
  await second.click("newSession");
  await until(() => !!postResolve, "second create request started");
  other.username = "bob";
  postResolve(json({ id: "s2", title: "s2" }));
  await until(() => second.get("status").textContent === "读取会话中…" && second.get("newSession").disabled,
    "account mismatch discarded create");
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(followUps, 0);
  assert.equal(second.get("chatTitle").textContent, "学习助手");
  assert.equal(second.get("messageInput").disabled, true);
  assert.equal(second.get("error").textContent, "");
  assert.equal(second.get("messages").childElementCount, 0);
  assert.ok(!second.get("sessionList").innerHTML.includes('data-session="s2"'));
}

async function delayedInitialLoadIgnoresAccountChange() {
  for (const stage of ["list", "messages"]) {
    const server = backend(), regular = server.fetch.bind(server);
    const gate = deferred();
    let listStarted = false, messagesStarted = 0;
    server.fetch = function (path, options = {}) {
      if (path === "/api/chat/sessions" && stage === "list") {
        listStarted = true;
        return gate.promise;
      }
      if (path === "/api/chat/sessions/s1/messages") {
        messagesStarted++;
        if (stage === "messages") return gate.promise;
      }
      return regular(path, options);
    };
    const ui = start(server);
    if (stage === "list") await until(() => listStarted, "initial list started");
    else await until(() => messagesStarted === 1, "initial messages started");
    assert.equal(ui.get("newSession").disabled, true);
    await ui.window.dispatch("storage", {
      key: "forge.auth.snapshot.v1",
      newValue: "null",
    });
    gate.resolve(stage === "list"
      ? json({ items: [{ id: "s1", title: "s1" }] })
      : json({
        session: { id: "s1", title: "s1" },
        items: [{ role: "assistant", content: "旧回复", session_id: "s1" }],
      }));
    await new Promise((resolve) => setTimeout(resolve, 10));
    assert.equal(ui.get("chatTitle").textContent, "学习助手");
    assert.equal(ui.get("messages").childElementCount, 0);
    assert.equal(ui.get("newSession").disabled, true);
    assert.equal(ui.get("messageInput").disabled, true);
    assert.equal(ui.get("error").textContent, "");
    if (stage === "list") assert.equal(messagesStarted, 0);
  }
}

async function explicitHintIntentOnly() {
  for (const [text, hint] of [
    ["为什么浏览器提示连接超时？请仔细解释。", false],
    ["帮我分析提示词工程的关键原则", false],
    ["给我一个提示框的设计示例", false],
    ["我想要提示信息的详细说明", false],
    ["不要只给提示，请完整解释", false],
    ["本题提示", true], ["给我一点提示", true],
    ["第 1 题我卡住了，能再给我一个提示吗？", true],
    ["请提示一下这道题该怎么入手", true], ["请给这道题一些提示", true],
    ["先引导我想想", true]
  ]) {
    const server = backend(), ui = await boot(server);
    server.post = () => stream(event("message.start", {}) + event("message.delta", {delta:"回答"}) +
      event("message.done", {message_id:"m"}));
    await ui.submit(text);
    const data = JSON.parse(server.posts[0].body);
    assert.equal(data.message, text);
    assert.equal(data.study_mode || "auto", hint ? "hint" : "auto", text);
  }
}

async function firstConsentRefusalIsNotAnUnknownReceipt() {
  const project = {error_category:"project_consent_required",not_dispatched:true};
  const reserved = "请根据本次确认的项目材料追问我一个问题。";
  for (const [status, reason, refused] of [[422,project,true],[422,{...project,not_dispatched:false},false],[503,project,false]]) {
    const other = backend(), page = await boot(other);
    other.lookup = () => json({}, 403);
    other.post = () => json(reason,status);
    await page.submit(reserved);
    assert.equal(other.posts.length,1);
    if (refused) {
      assert.equal(page.get("messageInput").value,reserved);
      assert.equal(page.get("send").disabled,false);
      assert.match(page.get("error").textContent,/重新确认本轮摘要/);
      assert.equal(page.bubbles().length,0);
      assert.equal(other.lookups.length,0);
    } else {
      assert.equal(page.get("status").textContent,"等待核对");
      assert.equal(other.lookups.length,1);
    }
  }
  const blocked = {error_category:"learning_consent_required",not_dispatched:true};
  const server = backend(), ui = await boot(server);
  const prompt = "我的第146题进度如何？";
  for (const fresh of [true, false]) {
    const api = backend(), p = await boot(api);
    api.lookup = () => json({}, 403);
    api.post = () => json({error_category:"coach_material_unavailable", not_dispatched:fresh},503);
    await p.submit(prompt);
    assert.equal(api.posts.length,1);
    assert.equal(api.lookups.length,fresh ? 0 : 1);
    if (fresh) {
      assert.equal(p.get("messageInput").value,prompt);
      assert.equal(p.bubbles().length,0);
      assert.match(p.get("error").textContent,/未扣额度/);
    } else assert.equal(p.get("status").textContent,"等待核对");
  }
  server.post = () => json(blocked,403);
  await ui.submit(prompt);
  assert.equal(ui.get("messageInput").value,prompt);
  assert.equal(ui.get("send").disabled,false);
  assert.match(ui.get("error").textContent,/记忆与授权/);
  assert.equal(ui.bubbles().length,0);
  assert.equal(server.lookups.length,0);
  assert.equal(server.posts.length,1);
  const reloaded = await boot(server,ui.tab);
  assert.equal(reloaded.get("status").textContent,"已连接");
  assert.equal(server.lookups.length,0);
  for (const [status, reason] of [[403,{}],[403,{error_category:blocked.error_category}],[404,blocked]]) {
    const other = backend(), page = await boot(other);
    other.post = () => json(reason,status);
    await page.submit(prompt);
    assert.equal(page.get("status").textContent,"等待核对");
    assert.equal(other.posts.length,1);
  }
}

async function codeAndLinksSurviveRendering() {
  const server = backend(), ui = await boot(server);
  const answer = "**检查 `list_node_values`** 和 [示例](/books/my_code_notes.html)。";
  server.post = () => stream(event("message.start", {}) + event("message.delta", { delta: answer }) +
    event("message.done", { message_id: "m" }));
  await ui.submit("查看示例");
  const expected = '<p><strong>检查 <code>list_node_values</code></strong> 和 ' +
    '<a href="/books/my_code_notes.html" target="_blank" rel="noopener noreferrer">示例</a>。</p>';
  assert.equal(ui.bubbles()[1], expected);
  server.rows = [{ role: "assistant", content: answer }];
  const reloaded = await boot(server, ui.tab, ui.local);
  assert.equal(reloaded.bubbles()[0], expected);
  for (const scheme of ["javascript", "data", "vbscript"]) {
    server.rows = [{ role: "assistant", content: "[文档](" + scheme + ":placeholder)" }];
    assert.deepEqual((await boot(server)).bubbles(), ["<p>文档</p>"]);
  }
}

async function markdownKeepsOperatorsAndAlwaysAdvances() {
  const server = backend();
  const answer = [
    "- ", "1. ", ">= 12 ms", "> -2.5", "- 0.5 °C", "+ 3 μs",
    "2*3*4 = 24", "2 * 3 * 4 = 24", "a**2 + b**2", "x*y*z",
    "## C#", "> 普通引用", "- **保留** *结论*", "42. 否", "43. 0",
  ].join("\n");
  server.rows = [{role:"assistant", content:answer}];
  const [result] = (await boot(server)).bubbles();
  assert.equal(result,
    "<p>- <br>1. <br>&gt;= 12 ms<br>&gt; -2.5<br>- 0.5 °C<br>+ 3 μs<br>" +
    "2*3*4 = 24<br>2 * 3 * 4 = 24<br>a**2 + b**2<br>x*y*z</p>" +
    "<h2>C#</h2><blockquote>普通引用</blockquote><ul><li><strong>保留</strong> <em>结论</em></li></ul>" +
    '<ol><li value="42">否</li><li value="43">0</li></ol>');
}

async function coachProposalRequiresUserDecision() {
  const server = backend(), requests = [];
  server.sessions = ["coach_abc"];
  const original = server.fetch.bind(server);
  server.fetch = (path, options) => {
    if (!path.startsWith("/api/chat/actions/")) return original(path, options);
    requests.push([path, options.method || "GET"]);
    if (options.method === "POST") throw new TypeError("lost receipt");
    return json({ status: "unknown" });
  };
  const ui = await boot(server);
  assert.equal(ui.get("coachCommands").hidden, false);
  ui.get("coachFull").textContent = "完整同步LeetCode";
  ui.get("messageInput").value = "保留草稿";
  await ui.click("coachFull");
  assert.equal(ui.get("messageInput").value, "保留草稿");
  ui.get("messageInput").value = "";
  await ui.click("coachFull");
  assert.equal(ui.get("messageInput").value, "完整同步LeetCode");
  assert.equal(server.posts.length, 0);
  server.post = () => stream(event("message.start", {}) + event("tool.confirmation_required", {
    action_id: "local", proposal: true, message: "将检查关联账号的全部历史提交"
  }) + event("message.done", {}));
  await ui.submit(ui.get("messageInput").value);
  const card = ui.get("messages").querySelector(".action-card");
  assert.match(card.querySelector(".action-description").textContent, /全部历史/);
  assert.equal(requests.length, 0);
  await card.querySelector("button").dispatch("click");
  await until(() => card.querySelector(".action-actions").hidden, "check original receipt only");
  assert.match(card.querySelector(".action-state").textContent, /不要重复提交/);
  assert.deepEqual(requests, [["/api/chat/actions/local/confirm", "POST"], ["/api/chat/actions/local", "GET"]]);
}

async function readOnlyActionReplayAndStaleOwner() {
  const server = backend();
  server.sessions = ["coach_abc"];
  server.post = () => stream(event("message.start", {}) + event("tool.receipt", {
    action_id: "local", status: "failed", display: "同步失败", confirmation_text: "同步近期记录"
  }) + event("message.done", {}));
  const ui = await boot(server);
  await ui.submit("同步LeetCode");
  const card = ui.get("messages").querySelector(".action-card");
  assert.equal(card.querySelectorAll("button").length, 0);
  assert.equal(card.querySelector(".action-state").textContent, "同步失败");
  server.username = "bob";
  await ui.submit("上一个账号的草稿");
  assert.equal(server.posts.length, 1);
  assert.equal(ui.get("messageInput").value, "");
  assert.equal(ui.get("messages").childElementCount, 0);
  assert.equal(ui.get("sessionList").childElementCount, 0);
}

async function lostActionReceiptsCanBeRetried() {
  for (const decision of ["confirm", "cancel"]) {
    const server = backend(), paths = [];
    server.legacy = true;
    server.actions = [{ action_id: "a1", display_name: "标记" }];
    const fetchNormally = server.fetch.bind(server);
    server.fetch = function (path, options) {
      if (!path.startsWith("/api/chat/actions/")) return fetchNormally(path, options);
      paths.push(path);
      if (paths.length === 1) throw new Error("connection closed before receipt");
      if (decision === "confirm" && paths.length === 2) return json({ error_category: "in_progress" }, 409);
      return json({ ok: true, status: decision === "confirm" ? "succeeded" : "cancelled" });
    };
    const ui = await boot(server);
    const card = ui.get("messages").querySelector(".action-card");
    const buttons = card.querySelectorAll("button");
    const selected = buttons[decision === "confirm" ? 0 : 1], opposite = buttons[decision === "confirm" ? 1 : 0];
    for (let i = 0; i < (decision === "confirm" ? 2 : 1); i++) {
      await selected.dispatch("click");
      await until(() => !selected.disabled, "original decision should be available for retry");
      assert.ok(opposite.disabled);
      assert.equal(card.querySelector(".action-actions").hidden, false);
    }
    await selected.dispatch("click");
    await until(() => card.querySelector(".action-actions").hidden, "terminal receipt");
    assert.ok(card.classes.has(decision === "confirm" ? "success" : "cancelled"));
    assert.ok(paths.every((p) => p === "/api/chat/actions/a1/" + decision));
    assert.equal(server.posts.length, 0);
  }
}

(async () => {
  await accountChangesWithoutFocus();
  await privateAttachmentRecovery();
  await readOnlyActionReplayAndStaleOwner();
  await coachProposalRequiresUserDecision();
  await lostActionReceiptsCanBeRetried();
  await codeAndLinksSurviveRendering();
  await markdownKeepsOperatorsAndAlwaysAdvances();
  await explicitHintIntentOnly();
  await firstConsentRefusalIsNotAnUnknownReceipt();
  await doubleClickCreatesOneSession();
  await initialLoadingOrdersHistoryAndNew();
  await emptyHistoryCreatesOneLoadingSession();
  await newSessionSingleFlightAndRecovery();
  await overlappingListRefreshKeepsCreatedSession();
  await newSessionAbortsOnAccountChange();
  await delayedInitialLoadIgnoresAccountChange();
  await editablePracticeReview();
  await explicitLargeAttachmentOnlyOnce();
  await lostDoneAndNewTurn();
  await frozenRetryAndReader();
  await reloadAndIsolation();
  await stopAndTerminalEffect();
  await deliveryBoundaries();
  await stopBeforeDispatchAndAttention();
  await emptyCoachResponseNeedsAReceipt();
  await coachRecoveryAndCancel();
  await disconnectedPreviewIsNotAReceipt();
  await optInAndRevokeCoachAccess();
  await withdrawalRacesWithCompletion();
  await withdrawalRacesWithNewSession();
  await staleCallbacksAndEdit();
  console.log("chat recovery: receipts, retries, reload, accounts, cancellation and stale callbacks passed");
})().catch((err) => { console.error(err); process.exitCode = 1; });
