// Run with node --test tests/test_coach_roadmap.cjs. No site or database required.
"use strict";
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");
const {build} = require("../assets/coach-roadmap.js");

const keys = ["pool", "delivery", "isolation", "evidence"];
const result = (day, correct, hinted = false, date = day === 1 ? "2028-02-24" : "2028-03-01") =>
  ({day, date, choice:1, hinted, correct, explanation:"不应传出"});
function card(topic, results = [], overrides = {}) {
  const done = results.length === 2;
  return {topic, source:"lab", day:results.length ? 7 : 1, due:done ? null : "2028-03-01",
    ready:!done, done, hinted:false, results, ...overrides};
}
const completed = topic => card(topic, [result(1, true), result(7, true)]);
const steps = plan => plan.steps.map(s => [s.topic, s.mode]);
const summary = (...results) => build([card("pool", results)], 5).topics[0];

test("browser and CommonJS agree without a document, clock or persisted state", () => {
  const context = {window:{}, Date:class extends Date {
    constructor(...args) { assert.equal(args.length, 1); super(...args); }
    static now() { assert.fail("Use only the provided snapshot"); }
  }};
  vm.runInNewContext(readFileSync(require.resolve("../assets/coach-roadmap.js"), "utf8"), context);
  const cards = [completed("pool"), card("isolation")];
  const browser = context.window.ForgeCoachRoadmap;
  assert.equal(JSON.stringify(browser.build(cards, 10)), JSON.stringify(build(cards, 10)));
  const prior = browser.build(cards, 15);
  prior.steps[0].reason = "changed";
  prior.topics.pop();
  assert.equal(JSON.stringify(browser.build([], 5)), JSON.stringify(build([], 5)));
  assert.equal(JSON.stringify(browser.build(cards, 15)), JSON.stringify(build(cards, 15)));
});

test("new users get an actionable first step and a related path within budget", () => {
  for (const minutes of [5, 10, 15]) {
    const plan = build([], minutes);
    assert.deepEqual(plan.topics, keys.map(topic => ({
      topic, attempted:0, unaided:0, correct:0, assisted:0, delayed:0, delayedCorrect:0,
      gapDays:null, status:"未开始"
    })));
    assert.equal(plan.totalMinutes, minutes);
    assert.deepEqual(steps(plan), keys.slice(0, minutes/5).map(topic => [topic, "practice"]));
    for (const step of plan.steps) {
      assert.equal(step.minutes, 5);
      assert.match(step.reason, /[一-龥]/);
    }
  }
  assert.deepEqual(steps(build([completed("delivery")], 5)), [["isolation", "practice"]]);
});

test("oldest due date wins, even before a prior miss or a hint-assisted review", () => {
  const cards = [
    card("delivery", [result(1, true), result(7, false)]),
    card("pool", [], {due:"2028-03-04"}),
    card("isolation", [result(1, true, true), result(7, true)]),
    card("evidence", [result(1, false)], {due:"2028-03-02", hinted:true})
  ];
  const plan = build(cards, 15);
  assert.deepEqual(steps(plan), [["evidence", "answer"], ["pool", "answer"], ["delivery", "practice"]]);
  assert.deepEqual(build([...cards].reverse(), 5).steps, plan.steps.slice(0, 1));
  assert.match(plan.steps[0].reason, /已到期.*提示/);
  assert.equal(plan.topics[3].attempted, 1);
  assert.equal(plan.topics[3].assisted, 0);
  assert.match(plan.topics[3].status, /提示/);
});

test("hinted results never affect correctness, delayed scores or recommendations", () => {
  const first = result(1, true);
  const assisted = summary(first, result(7, true, true));
  assert.deepEqual(assisted, {topic:"pool", attempted:2, unaided:1, correct:1, assisted:1,
    delayed:0, delayedCorrect:0, gapDays:6, status:"已完成两次练习"});
  const plans = [true, false].map(score =>
    build([card("pool", [first, result(7, score, true)])], 10));
  assert.deepEqual(plans[0], plans[1]);
  assert.deepEqual(steps(plans[0]), [["pool", "practice"], ["delivery", "practice"]]);
  assert.match(plans[0].steps[0].reason, /提示/);
  const later = summary(result(1, true, true), result(7, false));
  assert.equal(later.correct, 0);
  assert.equal(later.unaided, 1);
  assert.equal(later.delayed, 1);
  assert.equal(later.delayedCorrect, 0);
});

test("day-seven misses precede earlier misses corrected on retest", () => {
  const cards = [card("pool", [result(1, false), result(7, true)]),
    card("evidence", [result(1, false), result(7, false)])];
  const plan = build(cards, 10);
  assert.deepEqual(steps(plan), [["evidence", "practice"], ["pool", "practice"]]);
  assert.equal(plan.topics[0].delayedCorrect, 1);
  assert.match(plan.steps[0].reason, /再次换题/);
  assert.match(plan.steps[1].reason, /未看站内提示/);
  assert.doesNotMatch(JSON.stringify(plan), /独立|掌握|薄弱|能力/);
});

test("waiting protects a future card even after mistakes, hint use or a reschedule", () => {
  const waiting = keys.map((topic, i) => card(topic, i ? [result(1, false, i === 2)] : [],
    {ready:false, hinted:i === 3, due:"2024-01-01"}));
  const plan = build(waiting, 15);
  assert.deepEqual(plan.steps, []);
  assert.equal(plan.totalMinutes, 0);
  assert.ok(plan.topics.every(item => item.status.startsWith("等待") && item.gapDays === null));
  const mixed = build([waiting[0], ...keys.slice(1).map(completed)], 15);
  assert.deepEqual(mixed.steps, []);
  assert.deepEqual(steps(build(waiting.slice(0, 3), 15)), [["evidence", "practice"]]);
});

test("four fully correct cards offer a single cross-topic exercise, never another test", () => {
  const plan = build(keys.map(completed), 15);
  assert.deepEqual(steps(plan), [["evidence", "practice"]]);
  assert.equal(plan.totalMinutes, 5);
  assert.match(plan.steps[0].reason, /实验.*证据/);
});

test("actual Beijing calendar gap is independent of day-seven eligibility and hints", () => {
  const gap = (a, b) => summary(result(7, true, false, b), result(1, true, true, a));
  for (const [a, b, days] of [
    ["2028-02-24", "2028-03-01", 6], ["2027-12-29", "2028-01-05", 7],
    ["2028-02-29", "2028-03-10", 10], ["2028-03-01", "2028-03-01", 0],
    ["2027-02-29", "2027-03-01", null], ["2028-02-28", "2028-02-30", null],
    ["2028-03-02", "2028-03-01", null], ["2028-02-28", "2028-03-01T00:00:00Z", null],
    ["2028-2-01", "2028-02-08", null], [null, "2028-03-01", null], ["2028-03-01", "", null]
  ]) {
    const item = gap(a, b);
    assert.equal(item.gapDays, days);
    assert.equal(item.delayedCorrect, 1);
    assert.equal(item.delayed, 1);
  }
  assert.equal(summary(result(1, true)).gapDays, null);
  assert.equal(summary(result(7, true)).gapDays, null);
});

test("uses only approved fields, skips unknown topics and leaves frozen input unchanged", () => {
  const attempt = result(1, false, true);
  const current = card("delivery", [attempt]);
  for (const field of ["question", "options", "hint", "source", "choice", "explanation"]) {
    for (const obj of [current, attempt]) {
      Object.defineProperty(obj, field, {get() { assert.fail("Unexpected read of " + field); }});
    }
  }
  Object.defineProperty(attempt, "correct", {get() { assert.fail("Assisted score used"); }});
  Object.freeze(attempt);
  Object.freeze(current.results);
  const cards = Object.freeze([Object.freeze(current), card("__proto__"), card("other")]);
  const plan = build(cards, 15);
  assert.deepEqual(plan.topics.map(t => t.topic), keys);
  assert.deepEqual(steps(plan), [["delivery", "answer"], ["isolation", "practice"], ["evidence", "practice"]]);
  assert.doesNotMatch(JSON.stringify(plan), /__proto__|other|不应传出|2028-/);
});
