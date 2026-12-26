// Run with node tests/test_coach_lab.cjs. Exercise the public mount and its controls only.
"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");

// This fixture deliberately has no HTML parser, form submission, persistence or timers.
class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.dataset = {};
    this.attrs = {};
    this.parentNode = null;
    this.disabled = false;
    this.text = "";
  }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  get textContent() { return this.text + this.children.map(child => child.textContent).join(""); }
  set textContent(value) { this.replaceChildren(); this.text = String(value); }
  get firstElementChild() { return this.children[0]; }
  append(...children) {
    for (const child of children) {
      child.remove();
      child.parentNode = this;
      this.children.push(child);
    }
  }
  replaceChildren(...children) {
    for (const child of this.children) child.parentNode = null;
    this.children = [];
    this.text = "";
    this.append(...children);
  }
  remove() {
    if (this.parentNode) this.parentNode.children.splice(this.parentNode.children.indexOf(this), 1);
    this.parentNode = null;
  }
  contains(node) { return node === this || this.children.some(child => child.contains(node)); }
  focus() { document.activeElement = this; }
  click() {
    assert.equal(this.type, "button");
    if (!this.disabled) { this.focus(); this.onclick(); }
  }
  all() { return [this, ...this.children.flatMap(child => child.all())]; }
}
global.window = {};
global.document = {createElement: tag => new Element(tag)};
global.fetch = () => assert.fail("A local exercise must not make requests");
require("../assets/coach-lab.js");
const {mount} = window.ForgeCoachLab;

function fixture(topic) {
  const host = new Element("div");
  const drafts = [], saves = [], closes = [];
  const cleanup = mount(host, {
    topic, onDraft: (...args) => drafts.push(args),
    onSave: (...args) => saves.push(args), onClose: (...args) => closes.push(args)
  });
  const root = host.firstElementChild;
  assert.equal(root.dataset.topic, topic);
  assert.equal(root.tabIndex, 0);
  const find = (key, value) => root.all().find(el => el.dataset.lab === key &&
    (value === undefined || el.dataset.value === String(value)));
  const click = (key, value) => {
    const button = find(key, value);
    assert.ok(button, key + " " + value);
    button.click();
  };
  function key(name, modifiers = {}) {
    let prevented = false, stopped = false;
    root.onkeydown({key: name, preventDefault() { prevented = true; }, stopPropagation() { stopped = true; }, ...modifiers});
    assert.equal(stopped, prevented);
    return prevented;
  }
  function phase(name, step) {
    assert.equal(root.dataset.phase, name);
    assert.equal(root.dataset.step, String(step));
    assert.equal(!!find("result"), name === "result");
    assert.equal(!!find("save"), name === "result");
    assert.equal(!!find("draft"), step > 0);
    if (step) assert.equal(find("state").attrs.role, "status");
  }
  function draft() {
    const length = drafts.length;
    click("draft");
    assert.equal(drafts.length, length + 1);
    const args = drafts.at(-1);
    assert.equal(args.length, 1);
    const [text] = args;
    assert.equal(text.split("？").length, 2);
    assert.doesNotMatch(text, /预测|猜中|私有|历史|学情/);
    return text;
  }
  return {host, root, cleanup, find, click, key, phase, draft, drafts, saves, closes};
}

test("pool: every submission, capacity comparison and replay use the same snapshot", () => {
  const f = fixture("pool");
  f.phase("predict", 0);
  assert.equal(f.key("End"), false);
  assert.equal(f.find("capacity", 2).attrs["aria-pressed"], "true");
  assert.equal(f.find("state"), undefined);
  assert.doesNotMatch(f.root.textContent, /队列已满|第 3 个线程|吞吐量/);
  f.click("predict", "queue");
  assert.equal(document.activeElement, f.find("next"));
  assert.equal(f.find("prev").disabled, true);
  for (const capacity of [2, 3]) {
    const states = [];
    for (let step = 1; step <= 5; step++) {
      if (step > 1) f.click("next");
      f.phase(step === 5 ? "result" : "run", step);
      const view = f.find("state");
      const lanes = view.all().filter(el => el.className === "lab-lane");
      const cells = lanes.map(lane => lane.children.slice(1).map(cell => cell.textContent));
      const grow = capacity === 2 && step === 5;
      assert.deepEqual(cells[0], ["#1", step > 1 ? "#2" : "空", grow ? "#5" : "空", "空"]);
      assert.deepEqual(cells[1], ["#3", "#4", "#5"].slice(0, capacity).map((n, i) => step >= i + 3 ? n : "空"));
      assert.deepEqual(view.all().filter(el => el.className.includes("lab-new")).map(c=>c.textContent), ["#" + step]);
      states.push(view.textContent);
      if (step === 4) {
        assert.doesNotMatch(view.textContent, /#5|第 5 个任务|吞吐量/);
        const question = f.draft();
        assert.ok(question.includes("队列容量 " + capacity));
        assert.match(question, /第 4 步，任务 4 进入队列。线程接手任务 1、2，排队等待的任务为 3、4/);
        assert.doesNotMatch(question, /任务 5|吞吐量/);
      }
    }
    assert.equal(f.find("next").disabled, true);
    assert.equal(f.find("result").dataset.match, capacity === 2 ? "wrong" : "right");
    assert.match(f.draft(), /吞吐量/);
    const oldDraft = f.find("draft");
    f.click("prev");
    f.phase("run", 4);
    assert.equal(f.find("state").textContent, states[3]);
    oldDraft.click();
    assert.equal(f.drafts.length, capacity === 2 ? 2 : 4);
    assert.equal(f.key("ArrowRight"), true);
    assert.equal(f.find("state").textContent, states[4]);
    if (capacity === 2) {
      f.click("again");
      f.phase("predict", 0);
      assert.equal(f.find("capacity", 3).attrs["aria-pressed"], "true");
      assert.doesNotMatch(f.root.textContent, /队列已满|预测不同|任务 5/);
      f.click("predict", "queue");
    }
  }
  assert.deepEqual(f.saves, []);
  f.click("save");
  assert.deepEqual(f.saves, [["pool"]]);
});

for (const exit of ["before", "between", "after"]) {
  for (const dedup of [false, true]) {
    test("delivery: exit " + exit + ", atomic dedup " + dedup, () => {
      const f = fixture("delivery");
      f.click("exit", exit);
      f.click("dedup", dedup);
      f.phase("predict", 0);
      assert.doesNotMatch(f.root.textContent, /提交留下|命中|事务回滚|业务只生效/);
      const expected = {
        // Each tuple gives deliveries, committed business effects and broker acknowledgement.
        before: [[1,0,0],[1,0,0],[2,0,0],[2,1,0],[2,1,1]],
        between: [[1,0,0],[1,1,0],[1,1,0],[2,1,0],[2,dedup ? 1 : 2,0],[2,dedup ? 1 : 2,1]],
        after: [[1,0,0],[1,1,0],[1,1,1],[1,1,1],[1,1,1]]
      }[exit];
      const [deliveries, writes] = expected.at(-1);
      const events = {
        before: ["投递","退出","重投","提交","确认"],
        between: ["投递","提交","退出","重投",dedup ? "跳过" : "提交","确认"],
        after: ["投递","提交","确认","退出","重启"]
      }[exit];
      f.click("predict", deliveries + "-" + writes);
      const snapshots = [];
      for (const [i, [count, effects, ack]] of expected.entries()) {
        if (i) f.key("ArrowRight");
        f.phase(i === expected.length - 1 ? "result" : "run", i + 1);
        const view = f.find("state");
        const timeline = f.find("timeline").children;
        assert.deepEqual(timeline.map(el => el.textContent), events.slice(0, i + 1));
        assert.equal(timeline.at(-1).attrs["aria-current"], "step");
        const record = !dedup ? "未启用" : effects ? "已写入" : "暂无";
        const values = view.all().filter(el => el.className === "lab-fact").map(el => el.textContent);
        assert.deepEqual(values, ["投递" + count + " 次", "业务写入" + effects + " 次",
          "消息确认" + (ack ? "已确认" : "未确认"), "幂等记录" + record]);
        snapshots.push(view.textContent);
      }
      assert.equal(f.find("result").dataset.match, "right");
      assert.match(f.find("result").textContent, /本地事务.*外部.*下游/);
      const final = f.draft();
      assert.ok(final.includes("业务写入 " + writes + " 次"));
      assert.match(final, /分两次提交/);
      f.click("save");
      assert.deepEqual(f.saves, [["delivery"]]);
      for (let i = snapshots.length - 2; i >= 0; i--) {
        f.key("ArrowLeft");
        assert.equal(f.find("state").textContent, snapshots[i]);
      }
      const early = f.draft();
      assert.match(early, /第 1 步，首次投递.*业务写入 0 次.*未确认/);
      assert.doesNotMatch(early, /分两次提交|业务写入 [12] 次|命中|已写入|重投了/);
      assert.ok(early.includes(dedup ? "唯一业务编号" : "不做幂等去重"));
      assert.ok(early.includes(f.find("exit", exit).textContent + "退出"));
      f.key("End");
      assert.equal(f.find("state").textContent, snapshots.at(-1));
      f.click("again");
      f.phase("predict", 0);
      assert.equal(f.find("exit", "between").attrs["aria-pressed"], "true");
      assert.equal(f.find("dedup", exit === "between" ? !dedup : dedup).attrs["aria-pressed"], "true");
    });
  }
}

test("skip is neutral, changed conditions and reset discard predictions and old actions", () => {
  const f = fixture("pool");
  f.click("skip");
  for (const modifier of ["ctrlKey","shiftKey","altKey","metaKey","isComposing","defaultPrevented"]) {
    assert.equal(f.key("End", {[modifier]: true}), false);
  }
  assert.equal(f.key("Escape"), false);
  f.phase("run", 1);
  f.find("draft").focus();
  f.key("ArrowRight");
  f.phase("run", 2);
  assert.equal(document.activeElement, f.find("next"));
  f.key("End");
  assert.equal(f.find("result").dataset.match, "skipped");
  const save = f.find("save");
  f.click("capacity", 3);
  assert.equal(document.activeElement, f.find("capacity", 3));
  f.phase("predict", 0);
  save.click();
  assert.deepEqual(f.saves, []);
  f.click("predict", "thread");
  f.key("End");
  f.key("Home");
  f.phase("run", 1);
  f.click("reset");
  f.phase("predict", 0);
  assert.equal(f.find("capacity", 3).attrs["aria-pressed"], "true");
  assert.deepEqual(f.drafts, []);
  f.click("close");
  assert.deepEqual(f.closes, [[]]);
});

test("draft uses public values and the current frame, never page labels or guesses", () => {
  const f = fixture("delivery");
  f.click("predict", "1-1");
  f.key("End");
  assert.match(f.find("result").textContent, /你选了「投递 1 次，写入 1 次」/);
  f.find("exit", "between").dataset.value = "私有数据";
  f.find("state").textContent = "历史消息";
  const draft = f.draft();
  assert.match(draft, /提交后、确认前退出/);
  assert.match(draft, /投递 2 次，业务写入 2 次/);
  assert.doesNotMatch(draft, /你选了|投递 1 次/);
  f.click("dedup", true);
  f.phase("predict", 0);
  assert.equal(f.find("timeline"), undefined);
  assert.doesNotMatch(f.root.textContent, /你选了|重投了同一/);
});

test("PostgreSQL snapshots change the second ordinary read only", () => {
  const f = fixture("isolation");
  for (const prediction of ["new","old"]) {
    f.phase("predict", 0);
    f.click("predict", prediction);
    f.click("next");
    f.click("next");
    const before = f.find("state").textContent;
    assert.match(before, /已提交 5.*A 上次读值 8/);
    f.click("next");
    assert.equal(f.find("result").dataset.match, "right");
    assert.match(f.find("state").textContent, prediction === "new" ? /A 上次读值 5/ : /A 上次读值 8/);
    f.click("prev");
    assert.equal(f.find("state").textContent, before);
    f.click("next");
    f.click("again");
  }
});

test("independent mounts, optional callbacks, replacement and idempotent cleanup", () => {
  const first = fixture("delivery"), other = fixture("pool");
  first.click("skip");
  first.key("End");
  const draft = first.find("draft"), save = first.find("save");
  assert.throws(() => mount(first.host, {topic: "__proto__"}), TypeError);
  assert.equal(first.host.firstElementChild, first.root);
  const cleanup = mount(first.host, {topic: "pool"});
  const second = first.host.firstElementChild;
  draft.click();
  first.cleanup();
  first.cleanup();
  save.click();
  assert.deepEqual(first.drafts, []);
  assert.deepEqual(first.saves, []);
  assert.equal(first.host.firstElementChild, second);
  second.all().find(el => el.dataset.lab === "skip").click();
  second.onkeydown({key: "End", preventDefault() {}, stopPropagation() {}});
  assert.equal(second.dataset.phase, "result");
  assert.ok(!second.all().some(el => ["draft", "save", "close"].includes(el.dataset.lab)));
  cleanup();
  assert.equal(first.host.children.length, 0);
  other.phase("predict", 0);
  other.cleanup();
});
