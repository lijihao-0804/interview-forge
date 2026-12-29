// A plan for one server snapshot. Only _cards.ready decides when a card can open.
(function () {
  "use strict";

  // Follow a task through processing, delivery, data visibility and project reporting.
  const order = ["pool", "delivery", "isolation", "evidence"];
  const nextReason = {
    pool: "从线程池实验起步，先猜结果再验证。",
    delivery: "换到消息处理，试着改变一个条件。",
    isolation: "接着做事务隔离实验，比较两次观察。",
    evidence: "练习把观察到的结果讲成有依据的项目经历。"
  };
  const stepMinutes = 5;

  function status(card) {
    if (!card) return "未开始（演示后点「排进明天」计入）";
    if (card.done) return "已完成两次练习";
    if (!card.ready) return card.day === 7 ? "等待再次换题" : "等待首次换题";
    return card.hinted ? "待作答 · 已看提示" : "待作答";
  }

  function dayNumber(date) {
    // The server already supplies Beijing calendar dates. UTC gives each
    // calendar day one integer regardless of the viewer's time zone.
    if (typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date) || date.startsWith("0000")) return null;
    const midnight = new Date(date + "T00:00:00Z");
    if (!Number.isFinite(midnight.getTime()) || midnight.toISOString().slice(0, 10) !== date) return null;
    return midnight.getTime() / 86400000;
  }

  function summary(topic, card) {
    const stats = {topic, attempted:0, unaided:0, correct:0, assisted:0, delayed:0, delayedCorrect:0,
      gapDays:null, status:status(card)};
    let first = null, second = null;
    // A hint on the open card is not an attempt. Never use an assisted score.
    for (const result of card?.results ?? []) {
      if (result.day === 1) first = dayNumber(result.date);
      if (result.day === 7) second = dayNumber(result.date);
      stats.attempted++;
      if (result.hinted) {
        stats.assisted++;
        continue;
      }
      stats.unaided++;
      if (result.correct) stats.correct++;
      if (result.day === 7) {
        stats.delayed++;
        if (result.correct) stats.delayedCorrect++;
      }
    }
    if (first !== null && second !== null && second >= first) stats.gapDays = second - first;
    return stats;
  }

  function review(item) {
    const {topic} = item;
    if (item.delayedCorrect < item.delayed) {
      return {topic, priority:0, reason:"再次换题答错（未看站内提示），换个条件再练。"};
    }
    if (item.correct < item.unaided) {
      return {topic, priority:1, reason:"未看站内提示时有答错，换个条件再练。"};
    }
    if (item.assisted) return {topic, priority:2, reason:"作答时看过站内提示，这次先自己试。"};
    return null;
  }

  function build(cards, minutes = 5) {
    const saved = new Map();
    for (const card of cards) {
      if (order.includes(card.topic)) saved.set(card.topic, card);
    }
    const topics = order.map(topic => summary(topic, saved.get(topic)));
    const budget = Number(minutes);
    const limit = [5, 10, 15].includes(budget) ? budget / stepMinutes : 0;
    const steps = [];
    function add(topic, mode, reason) {
      if (steps.length < limit) steps.push({topic, mode, minutes:stepMinutes, reason});
    }

    // ISO dates only order already-open cards. Ties keep the fixed topic order.
    const due = order.map(topic => saved.get(topic)).filter(card => card?.ready && !card.done);
    due.sort((a, b) => a.due < b.due ? -1 : a.due > b.due ? 1 : 0);
    for (const card of due) {
      add(card.topic, "answer", card.hinted ? "已到期，本次看过提示，可继续作答。" :
        card.day === 7 ? "再次换题已到期，先试着不看提示作答。" : "首次换题已到期，先试着不看提示作答。");
    }

    // Keep the whole interval before the next test free of same-topic practice.
    const reviews = topics.filter(item => saved.get(item.topic)?.done).map(review).filter(Boolean);
    reviews.sort((a, b) => a.priority - b.priority);
    for (const item of reviews) add(item.topic, "practice", item.reason);
    if (topics.every(item => saved.get(item.topic)?.done && item.correct === 2)) {
      add("evidence", "practice", "四项练习均已完成，选一次实验，练习用证据说明项目贡献。");
    }

    const anchor = steps.at(-1)?.topic ?? topics.find(item => item.attempted)?.topic;
    const start = order.indexOf(anchor) + 1;
    for (let i = 0; i < order.length && steps.length < limit; i++) {
      const topic = order[(start + i) % order.length];
      if (!saved.has(topic)) add(topic, "practice", nextReason[topic]);
    }
    return {topics, steps, totalMinutes:steps.length * stepMinutes};
  }

  const api = Object.freeze({build});
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.ForgeCoachRoadmap = api;
})();
