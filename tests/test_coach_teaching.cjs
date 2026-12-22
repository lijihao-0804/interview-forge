// Exercise only the checked-in teaching modules, with no browser or network APIs.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const vm = require("node:vm");
const context = {window: {}};
for (const file of ["cache", "arrays", "structures", "traces", "teaching"]) {
  const src = fs.readFileSync(path.resolve(__dirname, "../assets/coach-" + file + ".js"), "utf8");
  vm.runInNewContext(src, context, {filename: file + ".js"});
}
const reg = context.window.ForgeTeachingExamples;
const keys = step => Array.from(step.cells, cell => cell.text.match(/^键(\d+)/)?.[1]).join("");
const {lru_cache: cache, binary_search: binary, sliding_window: sliding} = reg;
for (const capacity of [2, 3]) {
  const lru = cache.build({capacity, policy: 0});
  const lfu = cache.build({capacity, policy: 1});
  assert.equal(keys(lru[3]), "12");
  assert.equal(keys(lru[6]), capacity === 2 ? "43" : "423");
  assert.equal(keys(lfu[6]), capacity === 2 ? "41" : "421");
  assert.match(lfu[8].note, /最久没用/);
  assert.match(lru.at(-1).note, /返回 44/);
  assert.ok(lru.every(step => step.cells.length === capacity));
}
for (const [i, a] of [[1, 3, 5, 7, 9], [7], [1, 3, 7, 9], [], [1, 3, 3, 3, 7]].entries()) {
  for (const target of binary.options[1].values) {
    const steps = binary.build({sample: i + 1, target});
    const result = Number(steps.at(-1).label.split(" ")[1]);
    assert.ok(a.includes(target) ? a[result] === target : result === -1);
    assert.ok(steps.slice(0, -1).every(step => step.cells.filter(c => c.role === "active").length === 1));
  }
}
[2, 3, 1, 3, 5, 0, 1].forEach((best, i) => {
  assert.equal(sliding.build({sample: i + 1}).at(-1).label, "最长长度 " + best);
});
assert.match(sliding.build()[3].question, /窗口外/);
assert.match(sliding.build()[2].note, /\[0, 2\).*「ab」.*候选 b 在窗口内重复/);
// Locally typed cases cannot enter the public, persisted preset settings.
assert.equal(binary.tryInput("[-6, -1, 0, 0, 5]", "0").steps.at(-1).label,"返回 2");
assert.equal(binary.tryInput("[]", "8").steps.at(-1).label,"返回 -1");
assert.equal(binary.tryInput("8", "7").steps.at(-1).label, "返回 -1");
assert.deepEqual(Array.from(reg.array.tryInput("0，-9，0，4", "").steps.at(-1).cells,c=>c.text), ["-9","4","0","0"]);
assert.equal(sliding.tryInput("文a文b7").steps.at(-1).label,"最长长度 4");
assert.equal(sliding.tryInput("").steps.at(-1).label,"最长长度 0");
for (const raw of ["1,2,", "2,,3", "[2", "1.5", "0x10", "7e1", "2 5", "1000", "0,".repeat(12)+"0"]) {
  assert.throws(()=>reg.array.tryInput(raw));
}
for (const target of ["",null, 7,"1.2","-1000"]) assert.throws(()=>binary.tryInput("0",target));
assert.throws(()=>binary.tryInput("1,0","1"));
assert.throws(()=>reg.array.tryInput("[]"));
for (const raw of ["👩","a b","a\n","<br>","x".repeat(13)]) assert.throws(()=>sliding.tryInput(raw));
assert.deepEqual(binary.build({custom:[-4,3]}),binary.build());
console.log("Cache hit, eviction and frequency tie, 25 binary searches, 7 sliding windows passed");

const {spec, accepts} = context.window.ForgeTeaching;
assert.match(reg.dp.build().at(-1).question,/第 4 级.*第 3 级.*5 种和 3 种/);
const kinds = {lru_cache:146, binary_search:704, sliding_window:3, array:283, linked_list:206,
  tree:94, graph:207, dp:70, stack_queue:20, code_trace:1};
assert.deepEqual(Object.keys(reg).sort(), Object.keys(kinds).sort());
let traces = 0, frames = 0;
for (const [kind, problem_id] of Object.entries(kinds)) {
  const view = {v:1, kind, example_id:kind + "-v1", problem_id};
  assert.deepEqual({...spec(kind)}, view);
  assert.equal(accepts(view), true);
  for (const changes of [{v:"1"}, {problem_id:1e9}, {kind:"constructor"},
      {example_id:"fake"}, {settings:{}}, {code:"alert(1)"}, {url:"https://invalid.example"}]) {
    assert.equal(accepts({...view, ...changes}), false);
  }
  const model = reg[kind];
  assert.deepEqual(model.build(), model.build({}));
  const choices = model.options.reduce((states, {key, values, initial}) => {
    assert.ok(values.includes(initial) && values.every(Number.isSafeInteger));
    return states.flatMap(state => Array.from(values, v => ({...state, [key]:v})));
  }, [{}]);
  for (const options of choices) {
    const steps = model.build(Object.freeze(options));
    assert.deepEqual(steps, model.build(options));
    assert.ok(steps.length > 0 && steps.length <= 64);
    traces++;
    for (const s of steps) {
      frames++;
      for (const field of [s.label, s.note, s.question]) assert.ok(typeof field === "string" && field.trim());
      assert.ok(s.cells.length && s.cells.every(c => ["active","plain","done","muted","warn"].includes(c.role)
        && typeof c.text === "string" && c.text));
      if (s.code) assert.ok(Number.isSafeInteger(s.line) && s.line >= 1 && s.line <= s.code.length);
      for (const edge of s.links || []) {
        assert.ok(edge.length === 2 && edge.every(i => Number.isSafeInteger(i) && i >= 0 && i < s.cells.length));
      }
    }
  }
}
for (const invalid of [null, [], {}, "lru_cache", {kind:["lru_cache"]}, {kind:"__proto__"}]) assert.equal(accepts(invalid), false);
assert.deepEqual(Array.from(reg.array.build().at(-1).cells, c => c.text), ["1","3","2","0","0"]);
assert.deepEqual(Array.from(reg.linked_list.build().at(-1).links, e => e.join(">")), ["1>0","2>1"]);
assert.match(reg.tree.build().at(-1).note, /输出 \[2, 4, 1, 5, 3\]/);
assert.match(reg.graph.build().at(-1).label, /true$/);
assert.match(reg.graph.build({cycle:1}).at(-1).label, /false$/);
assert.deepEqual(Array.from(reg.dp.build()[4].cells, c => c.text.split(" · ")[1]), ["1 种","1 种","2 种","3 种","5 种","? 种"]);
assert.equal(reg.stack_queue.build()[2].cells[1].text, "栈顶 [");
assert.equal(reg.stack_queue.build({mode:2})[2].cells[0].text, "队首 (");
assert.equal(reg.stack_queue.build({mode:3}).at(-1).cells.at(-1).role, "warn");
assert.equal(reg.code_trace.build().at(-1).cells.at(-1).text, "pair = (1, 2)");
assert.deepEqual(Array.from(reg.linked_list.build({list:1}).at(-1).links, e => e.join(">")), ["0>1","1>2"]);
const circle = reg.linked_list.build({list:2});
assert.match(circle[1].note, /慢指针在 2，快指针在 3/);
assert.match(circle.at(-1).note, /慢指针在 3，快指针在 3/);
assert.match(reg.tree.build({recursive:1}).at(-1).note, /调用栈 \[\]，输出 \[2, 4, 1, 5, 3\]/);
assert.match(reg.graph.build({walk:1}).at(-1).note, /访问序 \[0, 1, 2, 3, 4\]/);
assert.match(reg.graph.build({walk:2}).at(-1).note, /访问序 \[0, 1, 3, 4, 2\]/);
assert.match(reg.stack_queue.build({mode:4}).at(-1).note, /等待天数 \[3, 2, 1, 0\]/);
console.log("10 view contracts,", traces, "deterministic variants,", frames, "steps passed");
