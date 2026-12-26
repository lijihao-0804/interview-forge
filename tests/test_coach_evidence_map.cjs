// node --test tests/test_coach_evidence_map.cjs
"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");

class Element {
  constructor(tag) {
    this.tag = tag;
    this.attrs = {};
    this.children = [];
    this.events = {};
    this.text = "";
    this.isConnected = true;
  }
  setAttribute(key, value) { this.attrs[key] = value; }
  set innerHTML(_) { assert.fail("no HTML interpretation"); }
  set textContent(value) { this.text = value; this.replaceChildren(); }
  get textContent() { return this.text + this.children.map(c => c.textContent).join(""); }
  append(...kids) { this.children.push(...kids); }
  replaceChildren(...kids) { this.children = kids; }
  all() { return [this, ...this.children.flatMap(c => c.all())]; }
  contains(node) { return this.all().includes(node); }
  addEventListener(key, listener) { this.events[key] = listener; }
  click() { this.events.click(); }
  focus() { this.focused = true; }
  querySelector(selector) { return this.all().find(n => "."+n.className === selector); }
  buttons(action) { return this.all().filter(n => n.attrs["data-action"] === action); }
  get(action, i) {
    const node = this.buttons(action).find(n => n.attrs["data-index"] === String(i));
    assert.ok(node, action+" "+i+" in "+this.textContent);
    return node;
  }
}
global.document = {createElement:tag => new Element(tag)};
global.window = {};
global.fetch = window.fetch = () => assert.fail("offline only");
for (const key of ["localStorage","sessionStorage","indexedDB"]) {
  Object.defineProperty(window,key,{get() { assert.fail("no persistence"); }});
}
require("../assets/coach-evidence-map.js");
const {render} = window.ForgeEvidenceMap;
const impl = {kind:"code", repo:"demo/store", path:"src/stock.ts", sha:"f".repeat(40)};
const manual = text => ({kind:"manual",text});
const host = () => new Element("div");

test("project, responsibility, implementation and tests are separate from authorship", () => {
  const box = host(), calls = [];
  const rows = Object.freeze([
    {kind:"pdf", text:"负责批次去重，延迟下降 12%。", project:"项目一：库存盘点",owner:"团队"},
    {...impl,text:"实现批次去重", raw:"function distinctBatch() {}"},
    {kind:"test",text:"验证批次去重，延迟降低 20%。", raw:"assert(distinctBatch())"},
    {kind:"document",text:"项目名称：库存盘点",owner:"非本人"}
  ].map(Object.freeze));
  render(box, rows, {focus:i => calls.push(["focus",i]), prioritize:i => calls.push(["prioritize",i])});
  assert.deepEqual(box.buttons("node").map(n => n.textContent),["S1 职责","S2 实现","S3 测试","S4 项目"]);
  assert.match(box.textContent,/标注 团队/);
  assert.equal(box.buttons("prioritize").length,0);
  assert.equal(box.buttons("link")[0].attrs["data-index"],"2");
  assert.match(box.get("link",2).textContent,/12% .*20%.*待核/);
  assert.match(box.get("link",1).textContent,/同对象候选.*批次去重/);
  box.get("expand",0).click();
  assert.match(box.get("link",3).textContent,/项目同名.*库存盘点/);
  box.get("link",1).click();
  assert.equal(box.get("node",1).attrs["aria-pressed"],"true");
  assert.ok(box.get("node",1).focused);
  assert.match(box.textContent,/标注 待确认/);
  assert.doesNotMatch(box.textContent,/标注 本人/);
  assert.deepEqual(calls,[]);
  box.get("focus",1).click();
  box.get("prioritize",1).click();
  assert.deepEqual(calls,[["focus",1],["prioritize",1]]);
  const stale = box.get("focus",1);
  render(box,rows,{focus:i => calls.push(["lookup",i])});
  stale.click();
  box.get("node",3).click();
  assert.equal(box.buttons("prioritize").length,0);
  box.get("focus",3).click();
  assert.deepEqual(calls.at(-1),["lookup",3]);
  assert.equal(calls.length,3);
  assert.ok(box.all().filter(n => n.tag === "button").every(n => n.type === "button"));
});

test("receipt citations are distinct from local matches and never create unsupported links", () => {
  const box = host();
  const rows = [{kind:"pdf",text:"负责页面回归"}, {kind:"code",text:"调用loadNext"}, {kind:"test",text:"断言非空"}];
  render(box, rows, {citations:[3,1,1,99,0,"untrusted"]});
  assert.equal(box.querySelector(".em-receipt").textContent,"本题引用 S1、S3");
  assert.match(box.textContent,/本页未匹配/);
  assert.equal(box.buttons("link").length,0);
  render(box, rows);
  assert.equal(box.querySelector(".em-receipt"),undefined);
});

test("matching an added line across selected sources is a clue, not proof of the revision", () => {
  const box=host();
  const file={...impl,repositoryRef:"local-reference"};
  for (const kind of ["commit","pull"]) {
    const delta={repo:file.repo,kind,sha:file.sha,repositoryRef:file.repositoryRef,matched_paths:[file.path]};
    render(box,[delta,file]);
    assert.match(box.textContent,/相同新增行/);
    assert.equal(box.get("link",1).attrs["data-source"],"candidate");
    assert.ok(!box.textContent.includes(file.path) && !box.textContent.includes(file.repositoryRef));
    render(box,[{...delta,repositoryRef:"different"},file]);
    assert.doesNotMatch(box.textContent,/相同新增行/);
  }
});

test("a fixed file is evidence of provenance only, names, pages and symbols are not", () => {
  const box = host();
  render(box,[{...impl,start:2,end:5,text:"延迟下降 25%"},{...impl,start:7,end:9,text:"延迟下降 15%"}]);
  assert.equal(box.get("link",1).attrs["data-source"],"fixed");
  assert.match(box.textContent,/同文件同提交/);
  assert.doesNotMatch(box.textContent,/数字待核/);
  for (const sha of ["f".repeat(9),undefined,"e".repeat(40)]) {
    render(box,[impl,{...impl,sha}]);
    assert.equal(box.get("link",1).attrs["data-source"],"candidate");
    assert.match(box.textContent,/版本待核/);
  }
  render(box,[impl,{...impl,repo:"another/store"}]);
  assert.equal(box.buttons("link").length,0);
  const doc = {kind:"document",title:"不显示文件全名",version:1,page:1};
  render(box,[doc,{...doc,page:2}]);
  assert.equal(box.get("link",1).attrs["data-source"],"candidate");
  assert.doesNotMatch(box.textContent,/不显示文件全名/);
  const current = {...doc,id:"doc-id",revision:"revision-key"};
  render(box,[current,{...current,page:2}]);
  assert.match(box.textContent,/同资料同版本/);
  assert.doesNotMatch(box.textContent,/doc-id|revision-key/);
  render(box,[{kind:"pdf",page:1},{kind:"pdf",page:1}]);
  assert.equal(box.buttons("link").length,0);
  render(box,[{...impl,raw:"def checkLot(id):"},{kind:"test",raw:"assert checkLot(3)"}]);
  assert.match(box.textContent,/同名符号.*待核/);
  assert.doesNotMatch(box.textContent,/checkLot|stock.ts|demo/);
});

test("different objects, metrics, units, baselines and unrelated terms never become contradictions", () => {
  const box = host();
  const first = {...manual("负责入库同步，耗时下降 12%"),project:"仓储系统"};
  for (const other of [
    "负责出库核对，耗时下降 10%", "实现入库同步，准确率下降 20%", "入库同步，耗时 12ms",
    "入库同步，耗时下降 12.00%", "入库同步，耗时下降 30%，耗时下降 12%",
    "入库同步，耗时降至 20%", "入库同步，耗时从 40% 降至 24%", "入库同步，耗时下降约 20%"
  ]) {
    render(box,[first,manual(other)]);
    assert.doesNotMatch(box.textContent,/数字待核/,other);
  }
  render(box,[first,{...manual("入库同步，耗时下降 20%"),project:"其他项目"}]);
  assert.equal(box.buttons("link").length,0);
  render(box,[first,{...first,text:"负责出库核对，耗时下降 20%"}]);
  assert.match(box.textContent,/项目同名/);
  assert.doesNotMatch(box.textContent,/数字待核/);
  render(box,[first,manual("入库同步耗时下降 20%")]);
  assert.match(box.textContent,/数字待核/);
  render(box,[manual("团队负责开发测试"),manual("负责开发测试")]);
  assert.equal(box.buttons("link").length,0);
  render(box,[manual("入库同步延迟 60 毫秒"),manual("入库同步延迟 90ms")]);
  assert.match(box.get("link",1).textContent,/60ms .*90ms/);
  box.get("node",1).click();
  assert.match(box.get("link",0).textContent,/90ms .*60ms/);
});

test("hostile input is inert, output bounded, empty, sparse or malformed input clears stale evidence", () => {
  const box = host();
  const attack = "<img src=x onerror=alert(1)>secret@hidden.test";
  const one = {kind:"code",text:attack,raw:"globalThis.unwanted = true",owner:attack,project:attack,path:attack};
  render(box,[one,one]);
  assert.equal(globalThis.unwanted,undefined);
  assert.doesNotMatch(JSON.stringify(box),/onerror|hidden.test|unwanted|src=x/);
  assert.equal(box.buttons("focus").length,0);
  render(box, [manual("填".repeat(100000))]);
  assert.match(box.textContent,/再选一条/);
  assert.doesNotMatch(box.textContent,/填/);
  for (const invalid of [null,undefined,{},[],[null],Array(3),[{}],[{kind:"toString"}],Array(9).fill(one)]) {
    render(box,invalid);
    assert.equal(box.buttons("node").length,0);
  }
  render(box,Array(8).fill(impl));
  assert.equal(box.buttons("node").length,8);
  assert.equal(box.buttons("link").length,2);
  box.get("expand",0).click();
  assert.equal(box.buttons("link").length,7);
  render(box,[]);
  assert.equal(box.textContent,"");
});
