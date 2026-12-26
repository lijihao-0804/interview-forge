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
    this.style = {};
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
  focus() { this.focused = true; }
  scrollIntoView() { this.scrolled = true; }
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
const MiB = 1024 * 1024;
const space = (files = [], text_bytes = 0, limit_bytes = 100 * MiB) => {
  const file_bytes = files.reduce((n, file) => n + file.size_bytes, 0);
  return {scope:"session-a", files, quota:{used_bytes:file_bytes + text_bytes, limit_bytes, file_bytes, text_bytes}};
};
const original = (name, size_bytes, n = 1) => ({
  id:"12121212-abcd-4d52-aabb-" + String(n).padStart(12, "0"),
  revision:"41414141-aaaa-4132-bbcd-000000000001", created_at:"2026-05-05T08:00:00Z",
  name, size_bytes, kind:name.split(".").at(-1).toLowerCase()
});
const blob = text => new Blob([text], {type:"application/octet-stream"});
const deferred = () => {
  let resolve;
  const promise = new Promise(r => { resolve = r; });
  return {promise, resolve};
};
function fixture(...initial) {
  const host = new Element("div"), log = [], chosen = [], revocations = [];
  const f = {host, log, chosen, revocations, scope:"session-a", responses:[{documents:initial}], accept:true,
    spaceLog:[], files:[], spaceResponses:[]};
  const api = async (url, options) => {
    if (url === "/api/chat/space") {
      f.spaceLog.push(options);
      const entry = f.spaceResponses.length ? f.spaceResponses.shift() :
        options.method === "GET" ? space(f.files) : new Error("Unexpected space POST");
      if (entry instanceof Error) throw entry;
      return entry;
    }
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
    for (const options of f.spaceLog) {
      assert.equal(options.method, "GET");
      assert.equal(options.cache, "no-store");
      assert.equal(options.body, undefined);
    }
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

function pickOriginal(f, file, replacing = false) {
  const input = f.box(replacing ? "选择替换原件" : "选择原件");
  input.files = [file];
  return input.fire("change");
}

test("originals use explicit file consent, byte-for-byte uploads and paired replacement revisions", async () => {
  const f = fixture({...doc("a"),size_bytes:2060});
  const file = new File(["第一份"], "记录 + 50%.txt");
  const saved = original(file.name, file.size);
  f.spaceResponses.push(space([], 2060, 1024 * MiB));
  await f.open();
  assert.match(f.host.textContent, /已用 2.01 KiB \/ 1 GiB/);
  assert.match(f.host.textContent, /TXT · 2.01 KiB · 1 页/);
  f.btn("文件原件").click();
  assert.equal(f.spaceLog.length, 1);
  pickOriginal(f, file);
  assert.ok(f.btn("确认上传").disabled);
  f.box("同意保存原件").check();
  const abandoned = f.btn("确认上传");
  f.btn("取消").click();
  abandoned.click();
  pickOriginal(f, file);
  assert.ok(f.btn("确认上传").disabled);
  assert.equal(f.spaceLog.length, 1);
  f.box("同意保存原件").check();
  const pending = deferred();
  f.spaceResponses.push(pending.promise);
  const submit = f.btn("确认上传"), sending = submit.click();
  submit.click();
  assert.equal(f.spaceLog.length, 2);
  const first = f.spaceLog[1];
  assert.equal(first.method, "POST");
  assert.equal(first.body, file);
  assert.deepEqual(first.headers, {"Content-Type":"application/octet-stream", "X-Space-Scope":"session-a",
    "X-Space-Name":encodeURIComponent(file.name), "X-Space-Consent":"1"});
  pending.resolve(space([saved], 2060, 1024 * MiB));
  await sending;
  assert.ok(f.host.textContent.includes(saved.name));
  const other = new File(["# 内容"], "新版.md");
  pickOriginal(f, other, true);
  assert.match(f.host.textContent, /记录 \+ 50%\.txt.*新版\.md/);
  assert.ok(f.btn("确认替换").disabled);
  const replacement = {...original(other.name, other.size), revision:"41414141-aaaa-4132-bbcd-000000000002"};
  f.spaceResponses.push(space([replacement]), space());
  f.box("同意保存原件").check();
  await f.btn("确认替换").click();
  assert.equal(f.spaceLog[2].body, other);
  assert.deepEqual(f.spaceLog[2].headers, {...first.headers, "X-Space-Id":saved.id,
    "X-Space-Revision":saved.revision, "X-Space-Name":encodeURIComponent(other.name)});
  f.btn("删除").click();
  assert.match(f.host.textContent, /无法恢复.*搜索授权不会改变/);
  assert.equal(f.spaceLog.length, 3);
  await f.btn("确认删除").click();
  assert.deepEqual(JSON.parse(f.spaceLog[3].body), {scope:f.scope,op:"drop",id:saved.id,revision:replacement.revision});
  assert.doesNotMatch(f.host.textContent, /新版\.md/);
  for (const options of f.spaceLog) {
    assert.equal(options.cache, "no-store");
    assert.equal(options.redirect, "error");
    assert.ok(options.signal instanceof AbortSignal);
  }
  f.btn("文本库").click();
  assert.ok(!f.box("搜索范围 · 文档a").disabled);
  assert.equal(f.log.length, 1);
  assert.deepEqual([f.chosen, f.revocations], [[], []]);
});

test("space import fetches a revision only by action, requires review and creates independent disabled text", async () => {
  const f = fixture();
  const content = "合成记录\r\n第二行", data = blob(content), file = original("条目.TXT", data.size);
  f.files = [file];
  await f.open();
  f.btn("文件原件").click();
  assert.equal(f.spaceLog.length, 1);
  f.spaceResponses.push(data, data);
  await f.btn("导入文本").click();
  const call = f.spaceLog[1];
  assert.deepEqual(JSON.parse(call.body), {op:"download",scope:f.scope,id:file.id,revision:file.revision});
  assert.equal(call.returnBlob, true);
  assert.equal(call.headers["Content-Type"], "application/json");
  assert.equal(f.find("textarea").value, "合成记录\n第二行");
  assert.match(f.host.textContent, /原件另行保留/);
  assert.doesNotMatch(f.host.textContent, /留在本机/);
  assert.ok(f.btn("确认保存").disabled);
  f.btn("取消").click();
  assert.equal(f.log.length, 1);
  await f.btn("导入文本").click();
  f.find("textarea").input("已核对记录");
  f.box("同意保存文字").check();
  f.responses.push({documents:[{...doc("a",false),size_bytes:15}],saved:"a"});
  f.spaceResponses.push(space([file], 15));
  await f.btn("确认保存").click();
  assert.deepEqual(f.log[1].body, {op:"save",scope:f.scope,consent:true,title:"条目",kind:"txt",
    pages:[{page:1,text:"已核对记录"}]});
  assert.ok(f.box("搜索范围 · 文档a").disabled);
  assert.ok(f.host.textContent.includes("已用 " + (file.size_bytes + 15) + " B"));
  f.responses.push({documents:[]});
  f.btn("删除").click();
  await f.btn("确认删除").click();
  f.btn("文件原件").click();
  assert.ok(f.host.textContent.includes(file.name));
  assert.equal(f.log.length, 3);
  assert.deepEqual(f.chosen, []);
});

test("filename/format filters are local, size gates differ for preview and original, replacement subtracts old bytes", async () => {
  const f = fixture();
  const big = original("合成图册.PDF", 10 * MiB), tiny = original("SAMPLE.md", 8, 2);
  f.spaceResponses.push(space([big,tiny], 90 * MiB - 8));
  await f.open();
  f.btn("文件原件").click();
  assert.ok(f.btn("导入文本").disabled);
  assert.ok(!f.btn("下载").disabled);
  f.box("筛选原件名称").input("sam");
  assert.ok(!f.btn("导入文本").disabled);
  assert.doesNotMatch(f.host.textContent, /图册/);
  const type = f.find("select","原件格式");
  type.value = "pdf";
  type.fire("change");
  assert.match(f.host.textContent, /没有匹配/);
  f.box("筛选原件名称").input("");
  assert.doesNotMatch(f.host.textContent, /SAMPLE/);
  assert.equal(f.spaceLog.length, 1);
  for (const file of [{size:0,name:"空.txt"},{size:10*MiB+1,name:"超额.pdf"},
    {size:2,name:"x.html"},{size:3,name:"../x.md"},{size:1,name:"\u202e.txt"}]) {
    pickOriginal(f, file);
    assert.doesNotMatch(f.host.textContent, /确认上传/);
  }
  pickOriginal(f, new File(["a"], "新增.md"));
  assert.match(f.host.textContent, /还需释放 1 B/);
  assert.ok(f.btn("确认上传").disabled);
  f.btn("取消").click();
  pickOriginal(f, {name:"等大.pdf",size:10*MiB}, true);
  f.box("同意保存原件").check();
  assert.ok(!f.btn("确认替换").disabled);
  assert.equal(f.spaceLog.length, 1);
});

test("space status, length and login failures fail closed without rendering a foreign receipt or retry", async () => {
  const stored = original("存档.txt",3);
  for (const [response, hint] of [
    [Object.assign(new Error("private"), {status:413}), /空间不足/],
    [Object.assign(new Error("private"), {status:409}), /版本/],
    [Object.assign(new Error("private"), {status:403}), /登录已变化/],
    [blob("too long"), /核对/], [new Blob(["abc"],{type:"text/html"}), /核对/]
  ]) {
    const f = fixture();
    f.files = [stored];
    await f.open();
    f.btn("文件原件").click();
    f.spaceResponses.push(response);
    await f.btn("导入文本").click();
    assert.match(f.message, hint);
    assert.doesNotMatch(f.host.textContent, /存档|private|待保存|导入文本/);
    assert.equal(f.spaceLog.length, 2);
  }
  const f = fixture(doc("a"));
  f.spaceResponses.push({...space([stored]),scope:"other"});
  await f.open();
  assert.equal(f.host.textContent, "");
  const g = fixture(doc("a"));
  g.spaceResponses.push(new Error("unavailable"));
  await g.open();
  assert.match(g.host.textContent, /暂时无法读取/);
  assert.ok(g.btn("撤销授权"));
});

test("late downloads, imports, mutations and list results never cross scope changes or re-open", async () => {
  const stored = original("存档.txt",3);
  for (const action of ["下载","导入文本","删除","上传原件","读取"]) {
    const f = fixture(), pending = deferred();
    f.files = [stored];
    let op;
    if (action === "读取") {
      f.spaceResponses.push(pending.promise);
      op = f.open();
    } else {
      await f.open();
      f.btn("文件原件").click();
      f.spaceResponses.push(pending.promise);
      if (action === "删除") {
        f.btn(action).click();
        op = f.btn("确认删除").click();
      } else if (action === "上传原件") {
        pickOriginal(f, new File(["abc"],"存档.txt"));
        f.box("同意保存原件").check();
        op = f.btn("确认上传").click();
      } else op = f.btn(action).click();
    }
    const last = f.spaceLog.at(-1);
    f.scope = "other";
    pending.resolve(["下载", "导入文本"].includes(action) ? blob("abc") : space([stored]));
    await op;
    assert.equal(f.host.textContent, "");
    assert.ok(last.signal.aborted);
    assert.equal(f.log.length, 1);
    assert.deepEqual(f.revocations, []);
  }
  const f = fixture(), pending = deferred();
  f.files = [stored];
  await f.open();
  f.btn("文件原件").click();
  const stale = f.btn("删除");
  f.spaceResponses.push(pending.promise);
  const reading = f.btn("导入文本").click();
  f.close();
  f.files = [];
  f.responses.push({documents:[doc("b")]});
  await f.open();
  pending.resolve(blob("abc"));
  await reading;
  stale.click();
  assert.match(f.host.textContent, /文档b/);
  assert.doesNotMatch(f.host.textContent, /存档|确认删除|待保存/);
  assert.equal(f.spaceLog.length, 3);
});

test("direct original entry, pagination, scoped refresh and ambiguous writes never report false success", async () => {
  const f = fixture();
  f.files = Array.from({length:21}, (_, n) => original("附件" + (n + 1) + ".txt",3,n + 1));
  await f.open(true);
  assert.equal(f.btn("文件原件").attrs["aria-pressed"], "true");
  assert.ok(f.btn("上一页").disabled);
  assert.doesNotMatch(f.host.textContent, /附件21\.txt/);
  const stale = f.btn("删除");
  f.btn("下一页").click();
  stale.click();
  assert.ok(f.btn("下一页").disabled);
  assert.match(f.host.textContent, /附件21\.txt/);
  assert.ok(f.box("筛选原件名称").focused);
  pickOriginal(f, new File(["new"], "附件21.txt"), true);
  f.box("同意保存原件").check();
  f.spaceResponses.push(space(f.files));
  await f.btn("确认替换").click();
  assert.match(f.message, /无法确认/);
  f.responses.push({documents:[]});
  await f.btn("重新读取个人库").click();
  assert.equal(f.btn("文件原件").attrs["aria-pressed"], "true");
  assert.deepEqual(f.spaceLog.map(o => o.method), ["GET","POST","GET"]);
  f.btn("删除").click();
  f.spaceResponses.push({...space([original("其他资料.md",3)]),scope:"session-b"});
  await f.btn("确认删除").click();
  assert.equal(f.host.textContent, "");
  assert.match(f.message, /登录已变化/);
});
