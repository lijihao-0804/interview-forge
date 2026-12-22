// #146 · lru_cache-v1. Local replay and registration inspired by Thesys
// Open Intelligent UI (MIT, Thesys Inc., 068982d3), chess/position.ts and
// library.ts. Original cache simulation, no third-party code or runtime.
(function (reg) {
  "use strict";

  // Keep the first five operations of the offline demo. The sixth separates
  // the policies at both capacities. Updating 4 then creates a frequency tie.
  const operations = [
    ["put", 1, 10], ["put", 2, 20], ["get", 1], ["put", 3, 30], ["get", 2],
    ["put", 4, 40], ["put", 4, 44], ["put", 5, 50], ["get", 4]
  ];
  const questions = [
    "写入键 1 后，还剩几个空位？",
    "再写入键 2，哪个键会排在最左边？",
    "读取键 1 后，两个键的顺序会变吗？",
    "写入键 3 需要腾位置吗？如果需要，谁会离开？",
    "现在读取键 2，还能命中吗？",
    "写入键 4 时，最久没用的键也是使用次数最少的键吗？",
    "把键 4 的值改成 44，会挤走另一个键吗？",
    "接着写入键 5。若多个键使用次数相同，该怎样取舍？",
    "再读键 4，会得到 40 还是 44？",
    "回到写入键 4 的那一步，切换策略。为什么被淘汰的键变了？"
  ];

  // Map iterates oldest first. Count only resident keys, before insertion.
  // This short teaching trace scans at most three entries for LFU.
  function victim(cache, lfu) {
    const oldest = cache.keys().next().value;
    if (!lfu) return [oldest, "它最久没有被使用"];
    const min = Math.min(...Array.from(cache.values(), entry => entry.count));
    const tied = Array.from(cache.keys()).filter(key => cache.get(key).count === min);
    return [tied[0], tied.length === 1
      ? `它只用了 ${min} 次，次数最少`
      : `键 ${tied.join("、")} 都用了 ${min} 次，其中键 ${tied[0]} 最久没用`];
  }

  function build(settings = {}) {
    const capacity = settings?.capacity === 3 ? 3 : 2;
    const lfu = settings?.policy === 1;
    const policy = lfu ? "LFU" : "LRU";
    const cache = new Map();
    const steps = [];

    function snapshot(label, note, active) {
      const cells = Array.from(cache, ([key, entry]) => ({
        text: `键${key} · ${entry.count}次`,
        role: key === active ? "active" : "plain"
      })).reverse();
      while (cells.length < capacity) cells.push({ text: "空位", role: "muted" });
      steps.push({ label, cells, note, question: questions[steps.length] });
    }

    const rule = lfu ? "LFU 先淘汰次数最少的键，同频时淘汰最久没用的键。" :
      "第 146 题用 LRU，只淘汰最久没用的键。";
    snapshot(`${policy} · 空缓存`, rule + "新键记 1 次，读中或更新再加 1 次。");
    for (const op of operations) {
      const [action, key, value] = op;
      const entry = cache.get(key);
      const label = `${policy} · ${action}(${op.slice(1).join(", ")})`;
      if (!entry && action === "get") {
        snapshot(label, `键 ${key} 未命中，返回 -1。顺序和次数都不变。`);
        continue;
      }

      let note;
      if (entry) {
        note = action === "get"
          ? `命中键 ${key}，返回 ${entry.value}。它现在是最近使用的键。`
          : `键 ${key} 的值从 ${entry.value} 改为 ${value}。更新也算一次使用，不占新位置。`;
        cache.delete(key);
      } else if (cache.size === capacity) {
        const [out, reason] = victim(cache, lfu);
        note = `淘汰键 ${out}，${reason}。再写入键 ${key}。`;
        cache.delete(out);
      } else {
        const left = capacity - cache.size - 1;
        note = `写入键 ${key}。` + (left ? `还剩 ${left} 个空位。` : "缓存刚好填满。");
      }
      cache.set(key, { value: value ?? entry.value, count: (entry?.count ?? 0) + 1 });
      snapshot(label, note, key);
    }
    return steps;
  }

  reg.lru_cache = {
    title: "LRU 与 LFU",
    intro: "左边是最近使用的键。缓存满了，最久没用和用得最少会选中同一个键吗？",
    options: [
      { label: "容量", key: "capacity", values: [2, 3], initial: 2 },
      { label: "策略（0 为 LRU，1 为 LFU）", key: "policy", values: [0, 1], initial: 0 }
    ],
    build
  };
})(window.ForgeTeachingExamples = window.ForgeTeachingExamples || {});
