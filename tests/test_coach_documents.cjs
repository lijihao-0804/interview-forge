// node --test tests/test_coach_documents.cjs
"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const {File} = require("node:buffer");

class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.attrs = {};
    this.events = {};
    this.value = this.text = "";
    this.checked = this.disabled = this.hidden = false;
    this.selectedIndex = 0;
  }
  setAttribute(name, value) { this.attrs[name] = value; }
  set textContent(value) { this.text = value; this.replaceChildren(); }
  get textContent() { return this.text + this.children.map(c => c.textContent).join(""); }
  set innerHTML(_) { assert.fail("Untrusted text must never become HTML"); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  contains(node) { return node === this || this.children.some(c => c.contains(node)); }
  all() { return [this, ...this.children.flatMap(c => c.all())]; }
  addEventListener(name, listener) { this.events[name] = listener; }
  fire(name) { return this.events[name]?.({target:this}); }
  click() { if (!this.disabled) return this.fire("click"); }
  check(on = true) { assert.ok(!this.disabled); this.checked = on; return this.fire("change"); }
  input(value) { this.value = value; return this.fire("input"); }
}
global.document = {createElement:tag => new Element(tag)};
global.window = {};
global.fetch = () => assert.fail("Use the injected API only");
for (const key of ["localStorage", "sessionStorage", "indexedDB"]) {
  Object.defineProperty(window, key, {get() { assert.fail("No browser persistence"); }});
}
require("../assets/coach-documents.js");
const doc = (id, enabled = true) =>
  ({id, revision:"r-" + id, version:1, title:"文档" + id, kind:"txt", pages:1, enabled});
const hit = (id, extra = {}) =>
  ({id, revision:"r-" + id, page:1, start:2, end:3, text:"示例记录\n单元测试", ...extra});
const deferred = () => {
  let resolve;
  const promise = new Promise(r => { resolve = r; });
  return {promise, resolve};
};
function fixture(...initial) {
  const host = new Element("div"), log = [], chosen = [], revocations = [];
  const f = {host, log, chosen, revocations, scope:"session-a", responses:[{documents:initial}], accept:true};
  const api = async (url, options) => {
    const body = options.body && JSON.parse(options.body);
    log.push({url, options, body});
    const entry = f.responses.shift();
    if (entry instanceof Error) throw entry;
    return entry;
  };
  Object.assign(f, window.ForgeDocuments.mount({
    host, api, scope:() => f.scope, note:text => { f.message = text; },
    revoke:id => revocations.push(id),
    choose:row => { if (f.accept) chosen.push(row); return f.accept; }
  }));
  f.find = (tag, name, index = 0) => {
    const el = host.all().filter(n => n.tag === tag && (!name || n.textContent === name ||
      n.attrs["aria-label"] === name))[index];
    assert.ok(el, "Missing " + tag + " " + name + " in " + host.textContent);
    return el;
  };
  f.btn = (name, i) => f.find("button", name, i);
  f.box = name => f.find("input", name);
  f.upload = (file, target = false) => {
    const el = f.box(target ? "选择新版文件" : "选择文档");
    el.files = [file];
    return el.fire("change");
  };
  f.checkAPI = () => {
    for (const {url, options, body} of log) {
      assert.equal(url, "/api/chat/documents");
      assert.equal(options.method, body ? "POST" : "GET");
      assert.equal(options.cache, "no-store");
      if (body) {
        assert.equal(body.scope, "session-a");
        assert.equal(options.headers["Content-Type"], "application/json");
      }
    }
  };
  return f;
}

test("local UTF-8 preview, edit invalidates consent, independent grant and scoped search", async () => {
  const f = fixture(), saved = {...doc("a", false), title:"笔记", kind:"md"};
  await f.open();
  await f.upload(new File(["# 简介\r\n早期记录"], "笔记.md"));
  assert.equal(f.find("textarea").value, "# 简介\n早期记录");
  assert.ok(f.btn("确认保存").disabled);
  f.box("同意保存文字").check();
  f.find("textarea").input("修改后的记录");
  assert.equal(f.box("同意保存文字").checked, false);
  f.box("同意保存文字").check();
  f.box("文档标题").input("笔记");
  assert.ok(f.btn("确认保存").disabled);
  assert.equal(f.log.length, 1);
  f.box("同意保存文字").check();
  f.responses.push({documents:[saved], saved:"a"});
  await f.btn("确认保存").click();
  assert.deepEqual(f.log[1].body, {scope:"session-a",op:"save",consent:true,title:"笔记",kind:"md",
    pages:[{page:1,text:"修改后的记录"}]});
  assert.ok(f.box("搜索范围 · 笔记").disabled);
  await f.btn("授权搜索").click();
  assert.ok(f.btn("确认授权").disabled);
  assert.equal(f.log.length, 2);
  f.box("同意授权搜索").check();
  const granted = {...saved, enabled:true, revision:"r2"};
  f.responses.push({documents:[granted]});
  await f.btn("确认授权").click();
  assert.deepEqual(f.log[2].body, {op:"grant", id:"a",revision:"r-a",consent:true,scope:"session-a"});
  assert.ok(f.btn("查找片段").disabled);
  f.box("搜索范围 · 笔记").check();
  f.box("查找关键词").input("记录 API");
  const result = hit("a", {revision:"r2",text:"修改后的记录",start:1,end:1});
  f.responses.push({documents:[granted], hits:[result]});
  await f.btn("查找片段").click();
  assert.deepEqual(f.log[3].body, {scope:"session-a",op:"search",query:"记录 API",allow:[{id:"a",revision:"r2"}]});
  assert.equal(f.chosen.length, 0);
  f.accept = false;
  const add = f.btn("加入本次资料");
  await add.click();
  assert.equal(add.disabled, false);
  f.accept = true;
  await add.click();
  await add.click();
  assert.deepEqual(f.chosen, [{...result, title:"笔记",version:1}]);
  assert.ok(f.host.contains(add));
  f.box("查找关键词").input("");
  assert.equal(f.host.contains(add), false);
  f.checkAPI();
});

test("strict text, private inputs, title and size gates send no content", async () => {
  const f = fixture();
  await f.open();
  for (const file of [new File([Uint8Array.of(0xc3,0x28)], "a.txt"),new File(["<a href='/'>x</a>"], "a.md"),
    new File(["%PDF-1.7"], "a.txt"), new File(["!"], "a.html"), new File(["a".repeat(120001)], "a.txt"),
    {name:"excess.pdf",size:5*1024*1024+1}]) {
    await f.upload(file);
    assert.ok(!f.host.all().some(n => n.tag === "textarea"));
  }
  await f.upload(new File(["初稿"], "测试.txt"));
  const title = f.box("文档标题"), area = f.find("textarea"), agree = f.box("同意保存文字");
  for (const text of ["", "a/b", "字".repeat(101), "邮箱：example@test.invalid"]) {
    title.input(text);
    assert.ok(agree.disabled);
  }
  title.input("练习笔记");
  for (const text of ["密码：example", "姓名\n合成示例", "API_KEY=EXAMPLE", "example@test.invalid",
    "Bearer example.000", "javascript:alert(1)", "<img src=x>", "\0", "\u202e", "字".repeat(120001)]) {
    area.input(text);
    assert.ok(agree.disabled);
    await f.btn("确认保存").click();
  }
  area.input("字".repeat(119999) + "🌱");
  assert.equal(agree.disabled, false);
  assert.equal(f.log.length, 1);
});

test("PDF warnings, original page numbers, text-only save and prompt disposal", async () => {
  const f = fixture(), called = [];
  const pdf = {pages:[{page:1, text:"分栏正文",columns:true}, {page:2,text:"",needsOCR:true},
    {page:3, text:"最后一页"}], render:n => called.push(n), destroy:() => called.push("destroy")};
  window.ForgeCoachPDF = {parse:async () => pdf};
  await f.open();
  await f.upload(new File(["binary-never-posted"], "文档.pdf"));
  assert.match(f.host.textContent, /第 2 页.*扫描件/);
  assert.match(f.host.textContent, /分栏顺序/);
  const select = f.find("select");
  select.selectedIndex = 1;
  select.fire("change");
  const details = f.find("details");
  details.open = true;
  await details.fire("toggle");
  assert.deepEqual(called, [2]);
  f.find("textarea").input("手动补录");
  f.box("同意保存文字").check();
  f.responses.push({saved:"p", documents:[{...doc("p", false), pages:3, kind:"pdf"}]});
  await f.btn("确认保存").click();
  assert.deepEqual(f.log[1].body.pages,[{page:1,text:"分栏正文"},{page:2,text:"手动补录"},{page:3,text:"最后一页"}]);
  assert.ok(!f.log[1].options.body.includes("binary-never-posted"));
  assert.deepEqual(called, [2,"destroy"]);
  f.close();
  f.close();
  assert.equal(f.host.textContent, "");
});

test("empty-query browse caps allow at five, rejects stale, out-of-scope and oversized excerpts", async () => {
  const many = Array.from({length:20}, (_,i) => doc(String(i)));
  const f = fixture(...many);
  await f.open();
  assert.ok(f.btn("添加文档").disabled);
  for (let i=0;i<6;i++) f.box("搜索范围 · 文档" + i).check();
  assert.equal(f.box("搜索范围 · 文档5").checked, false);
  f.responses.push({documents:many, hits:[hit("3")]});
  await f.btn("查找片段").click();
  assert.equal(f.log[1].body.query, "");
  assert.equal(f.log[1].body.allow.length, 5);
  const old = f.btn("加入本次资料");
  f.box("搜索范围 · 文档3").check(false);
  old.click();
  assert.equal(f.chosen.length, 0);
  for (const hits of [[hit("1")], [hit("0",{revision:"stale"})], [hit("0",{text:"字".repeat(351)})],
    [hit("0",{start:4,end:1})], [hit("0",{text:"<svg onload=x>"})], Array(13).fill(hit("0"))]) {
    f.responses.push({documents:many}, {documents:many,hits});
    await f.open();
    f.box("搜索范围 · 文档0").check();
    await f.btn("查找片段").click();
    assert.ok(!f.host.textContent.includes("加入本次资料"));
    assert.ok(!f.host.textContent.includes("示例记录"));
  }
  f.checkAPI();
});

test("revision changes invalidate selected rows, and a repeated click cannot dispatch twice", async () => {
  for (const op of ["save","revoke","drop"]) {
    const f = fixture(doc("d"));
    await f.open();
    if (op === "save") {
      await f.upload(new File(["新版"], "file.txt"), true);
      f.box("同意保存文字").check();
    } else f.btn(op === "drop" ? "删除" : "撤销授权").click();
    const submit = f.btn({save:"确认更新", revoke:"确认撤销", drop:"确认删除"}[op]);
    const pending = deferred();
    f.responses.push(pending.promise);
    const request = submit.click();
    submit.click();
    assert.equal(f.log.length, 2);
    const data = f.log[1].body;
    assert.equal(data.op, op);
    assert.equal(data.id, "d");
    assert.equal(data.revision, "r-d");
    assert.equal(data.consent, op === "save" ? true : undefined);
    pending.resolve({saved:"d",documents:op === "drop" ? [] :
      [{...doc("d", false), version:op === "save" ? 2 : 1,revision:"changed"}]});
    await request;
    assert.deepEqual(f.revocations, ["d"]);
    if (op === "save") assert.match(f.host.textContent, /v2 · 未授权/);
    f.checkAPI();
  }
});

test("late responses, PDFs and detached controls cannot cross close, reentry or a changed login", async () => {
  const f = fixture(doc("a"));
  await f.open();
  const late = deferred();
  f.responses.push(late.promise, {documents:[doc("b")]});
  f.box("搜索范围 · 文档a").check();
  const search = f.btn("查找片段").click();
  f.close();
  assert.ok(f.log[1].options.signal.aborted);
  await f.open();
  late.resolve({documents:[doc("a")], hits:[hit("a")]});
  await search;
  assert.match(f.host.textContent, /文档b/);
  assert.doesNotMatch(f.host.textContent, /文档a|示例记录/);
  const pdf = deferred();
  let destroyed = 0;
  window.ForgeCoachPDF = {parse:() => pdf.promise};
  const reading = f.upload(new File(["x"], "旧资料.pdf"));
  f.close();
  f.responses.push({documents:[doc("new")]});
  await f.open();
  pdf.resolve({destroy:() => destroyed++});
  await reading;
  assert.equal(destroyed, 1);
  assert.match(f.host.textContent, /文档new/);
  f.scope = "session-b";
  f.btn("删除").click();
  assert.equal(f.host.textContent, "");
  f.responses.push({scope:"session-a",documents:[doc("private")]});
  await f.open();
  assert.equal(f.host.textContent, "");
  assert.deepEqual(f.chosen, []);
});

test("unchanged synchronously checks all visible authorizations, including unselected documents", async () => {
  const a = doc("a"), b = doc("b"), off = doc("c", false);
  const f = fixture(a, b, off);
  assert.equal(f.unchanged([]), true);
  const opening = f.open();
  assert.equal(f.unchanged([]), true);
  await opening;
  assert.equal(f.unchanged([b, a]), true);
  assert.equal(f.unchanged([doc("new"), {...off, enabled:true, revision:"later"}, b, a]), true);
  assert.equal(f.unchanged([a, off]), false);
  assert.equal(f.unchanged([a, {...b, enabled:false}]), false);
  assert.equal(f.unchanged([a, {...b, revision:"regranted"}]), false);
  assert.equal(f.unchanged([a, {...b, version:2}]), false);
  assert.equal(f.unchanged([a, b]), true);
  assert.equal(f.log.length, 1);
  assert.deepEqual(f.revocations, []);
  f.box("搜索范围 · 文档a").check();
  f.responses.push({documents:[a,b,off], hits:[hit("a")]});
  const search = f.btn("查找片段").click();
  assert.equal(f.unchanged([]), true);
  await search;
  assert.ok(f.btn("加入本次资料"));
  assert.equal(f.unchanged([{...a,revision:"other"},b]), false);
  assert.equal(f.unchanged([a]), false);
  assert.equal(f.unchanged([a,b]), true);
  f.close();
  assert.equal(f.unchanged([]), true);
});

test("polling skips local changes then uses the newly rendered catalog", async () => {
  const a = doc("a"), b = doc("b");
  const f = fixture(a,b);
  await f.open();
  f.btn("撤销授权").click();
  const changed = {...a, enabled:false, revision:"off"};
  f.responses.push({documents:[changed,b]});
  const write = f.btn("确认撤销").click();
  assert.equal(f.unchanged([]), true);
  await write;
  assert.equal(f.unchanged([b]), true);
  assert.equal(f.unchanged([changed]), false);
  assert.deepEqual(f.revocations, ["a"]);
  f.box("搜索范围 · 文档b").check();
  const newer = {...b, revision:"replaced", version:2};
  f.responses.push({documents:[changed,newer], hits:[hit("b")]});
  await f.btn("查找片段").click();
  assert.doesNotMatch(f.host.textContent, /示例记录|加入本次资料/);
  assert.equal(f.unchanged([b]), false);
  assert.equal(f.unchanged([newer]), true);
  assert.deepEqual(f.revocations, ["a","b"]);
});
