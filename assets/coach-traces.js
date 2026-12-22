// Design reference only: Thesys Open Intelligent UI, library.ts and chess/position.ts.
// MIT, Copyright (c) 2026 Thesys Inc. No third-party source is bundled.
// https://github.com/thesysdev/open-intelligent-ui/blob/068982d3135664386641faab7f2c31feebb1969f/LICENSE
(function (reg) {
  "use strict";

  reg.dp = {
    title: "爬楼梯 · 最后一步",
    intro: "楼梯有 5 级，每次走 1 级或 2 级。按最后一步分组，怎样才能数得不重不漏？",
    options: [],
    build() {
      const ways = [1];
      const steps = [];
      function show(label, note, question) {
        const current = ways.length - 1;
        const cells = Array.from({ length: 6 }, (_, i) => ({
          text: `${i} 级 · ${ways[i] ?? "?"} 种`,
          role: i === current ? "active" : i > current ? "muted" : "done",
        }));
        steps.push({ label, cells, note, question });
      }
      show("从地面出发", "留在第 0 级只有一种走法，就是一步也不走。", "到第 1 级能走几种路线？");
      ways.push(1);
      show("走到第 1 级", "只能从地面跨 1 级。", "到第 2 级时，最后一步可以从哪两级出发？");
      // Leave the target blank so the learner can predict it from the two prior counts.
      for (let i = 2; i < 5; i++) {
        const one = ways[i - 1];
        const two = ways[i - 2];
        ways.push(one + two);
        show(
          `走到第 ${i} 级`,
          `从第 ${i - 1} 级跨 1 级有 ${one} 种，从第 ${i - 2} 级跨 2 级有 ${two} 种。两组的最后一步不同。`,
          i === 4 ? "到第 5 级要从第 4 级或第 3 级出发。把这两级的 5 种和 3 种走法合起来，一共多少种？" : `第 ${i + 1} 级要用到哪两个计数？`,
        );
      }
      return steps;
    },
  };

  function bracketSteps(input) {
    const stack = [];
    const closing = { "(": ")", "[": "]" };
    const steps = [];
    function show(label, note, question, mismatch = false) {
      const cells = stack.map((ch, i) => ({
        text: i === stack.length - 1 ? `栈顶 ${ch}` : ch,
        role: i === stack.length - 1 ? (mismatch ? "warn" : "active") : "plain",
      }));
      if (!cells.length) cells.push({ text: "空栈", role: steps.length ? "done" : "muted" });
      steps.push({ label, cells, note, question });
    }
    show(`读入 ${input}`, "从左到右读，栈里只放还没配对的左括号。", "读到第一个左括号时，该把它放在哪里？");
    for (let i = 0; i < input.length; i++) {
      const ch = input[i];
      const top = stack[stack.length - 1];
      let note;
      if (closing[ch]) {
        stack.push(ch);
        note = `把 ${ch} 压入栈顶。最近打开的括号要最先关闭。`;
      } else if (closing[top] === ch) {
        stack.pop();
        note = `${ch} 与栈顶 ${top} 配成一对，弹出 ${top}。`;
      } else {
        show(
          `读到 ${ch} · 暂停`,
          `栈顶 ${top} 等待的是 ${closing[top]}，这一步没有弹出元素。`,
          "能跳过栈顶，直接和更早的左括号配对吗？",
          true,
        );
        break;
      }
      const next = input[i + 1];
      show(
        `第 ${i + 1} 个字符 · ${ch}`,
        note,
        next ? `接下来读到 ${next}，栈顶会怎样变化？` : "字符已读完，还需要检查栈的什么状态？",
      );
    }
    return steps;
  }

  function queueSteps() {
    const queue = [];
    const steps = [];
    function show(label, note, question) {
      const cells = queue.map((ch, i) => ({
        text: i === 0 ? `队首 ${ch}` : `队尾 ${ch}`,
        role: i === 0 ? "active" : "plain",
      }));
      if (!cells.length) cells.push({ text: "空队列", role: steps.length ? "done" : "muted" });
      steps.push({ label, cells, note, question });
    }
    show("对照 · 先进先出", "把两个左括号当作普通元素排队，观察取出顺序。", "先放入 (，谁在队首？");
    for (const ch of "([") {
      queue.push(ch);
      show(
        `${ch} 入队`,
        "新元素从队尾加入，取出时从队首开始。",
        queue.length === 1 ? "再放入 [，队首会换吗？" : "现在出队，取出的是 ( 还是 [？",
      );
    }
    while (queue.length) {
      const first = queue.shift();
      show(
        `${first} 出队`,
        `取走最早入队的 ${first}。`,
        queue.length ? "再出队一次，会取出谁？" : "读到 ( [ ] 时，为什么先取出的 ( 无法匹配 ]？",
      );
    }
    return steps;
  }

  reg.stack_queue = {
    title: "有效括号 · 栈与队列",
    intro: "读完 ( 和 [ 后，下一次取出的是哪一个？切换示例比较顺序。",
    options: [{ label: "示例", key: "mode", values: [1, 2, 3, 4], initial: 1 }],
    build(settings = {}) {
      if (settings.mode === 4) return monotonicSteps();
      if (settings?.mode === 2) return queueSteps();
      return bracketSteps(settings?.mode === 3 ? "([)]" : "([])");
    },
  };

  reg.code_trace = {
    title: "两数之和 · 逐行走查",
    intro: "目标是 6。同一个位置的 3 能用两次吗？",
    options: [],
    build() {
      const nums = [3, 2, 4];
      const target = 6;
      // Display only. Each frame shows the state just after its highlighted line.
      const code = [
        `nums, target = [${nums.join(", ")}], ${target}`,
        "seen = {}",
        "for i, x in enumerate(nums):",
        "    need = target - x",
        "    if need in seen:",
        "        pair = (seen[need], i)",
        "        break",
        "    seen[x] = i",
      ];
      const steps = [];
      const seen = new Map();
      let i, x, need, pair;
      function show(line, label, note, question) {
        const entries = Array.from(seen, ([key, index]) => `${key}: ${index}`);
        const cells = [
          { text: `i = ${i ?? "—"}`, role: line === 3 ? "active" : "plain" },
          { text: `x = ${x ?? "—"}`, role: line === 3 ? "active" : "plain" },
          { text: `need = ${need ?? "—"}`, role: line === 4 ? "active" : "plain" },
          {
            text: line === 1 ? "seen 未创建" : `seen = {${entries.join(", ")}}`,
            role: [2, 5, 8].includes(line) ? "active" : "plain",
          },
        ];
        if (pair) cells.push({ text: `pair = (${pair.join(", ")})`, role: "done" });
        steps.push({ label, cells, note, question, code: code.slice(), line });
      }
      show(1, "准备输入", "每一步显示高亮行走完后的状态。横线表示还没有赋值。", "想找到另一个数的下标，需要记住什么？");
      show(2, "建立空表", "seen 用数值作键，记录它出现过的下标。", "第一轮的下标和值分别是多少？");
      for ([i, x] of nums.entries()) {
        show(
          3,
          `取出下标 ${i} 的数`,
          i === 0 ? "下标从 0 开始。" : "此时 need 还是上一轮的值。",
          `要和 ${x} 凑成 ${target}，还差多少？`,
        );
        need = target - x;
        show(4, "计算差值", `${target} 减 ${x} 得到 ${need}。`, `表里已有键 ${need} 吗？`);
        if (seen.has(need)) {
          show(5, "查表命中", `键 ${need} 对应更早的下标 ${seen.get(need)}。`, "接下来该记录哪两个下标？");
          pair = [seen.get(need), i];
          show(6, "记录下标", "pair 保存两个位置。", "下一行会跳出循环，还是把当前数写进表？");
          show(7, "跳出循环", "匹配后跳过写表，seen 保持原样。", "如果第一轮先写表再查找，会误用哪个位置？");
          break;
        }
        show(5, "没有命中", `表中没有键 ${need}，跳过缩进的两行。`, "将要写入的键和值分别是什么？");
        seen.set(x, i);
        show(8, "记下当前位置", `写入键 ${x}，对应下标 ${i}。`, "回到循环开头，接下来会读到哪个数？");
      }
      return steps;
    },
  };

  function monotonicSteps() {
    const temps = [73, 71, 71, 74];
    const wait = temps.map(() => "?");
    const stack = [];
    const steps = [];

    function show(label, note, question, finished = false) {
      const cells = stack.map((day, i) => ({
        text: `第${day + 1}天 ${temps[day]}°`,
        role: finished ? "done" : i === stack.length - 1 ? "active" : "plain",
      }));
      if (!cells.length) cells.push({ text: "空栈", role: "muted" });
      steps.push({ label, cells, note: `${note} 等待天数 [${wait.join(", ")}]。`, question });
    }

    show("每日温度 · 单调栈", `气温依次为 ${temps.join("、")}°F。栈顶在右边，栈中只存还在等升温的日期。`,
      "第 1 天入栈后，第二天的 71° 能让它出栈吗？");
    for (const [day, temp] of temps.entries()) {
      while (stack.length && temp > temps[stack[stack.length - 1]]) {
        const earlier = stack.pop();
        wait[earlier] = day - earlier;
        show(`第 ${day + 1} 天 · 弹出第 ${earlier + 1} 天`,
          `${temp}° 比 ${temps[earlier]}° 高。第 ${earlier + 1} 天等了 ${day + 1} − ${earlier + 1} = ${wait[earlier]} 天。`,
          stack.length ? `${temp}° 也比新栈顶的温度高吗？` : "栈已空，今天的日期该放在哪里？");
      }
      const top = stack[stack.length - 1];
      stack.push(day);
      show(`第 ${day + 1} 天 · ${temp}° 入栈`,
        top === undefined ? "空栈中放入今天的日期。"
          : temp === temps[top] ? "同温不算升温。两个日期都要保留，各自计算等待天数。"
          : "今天更冷，把日期压在栈顶。栈内温度从左到右不升。",
        day + 1 < temps.length ? `明天是 ${temps[day + 1]}°，栈顶会出栈吗？` : "没有后续日期了，栈里剩下的日期该填几天？");
    }
    for (const day of stack) wait[day] = 0;
    show("扫描结束", "栈中剩下的日期没有遇到更暖的一天，记为 0。",
      "第 2 天和第 3 天温度相同，为什么等待天数不同？", true);
    return steps;
  }
})(window.ForgeTeachingExamples = window.ForgeTeachingExamples || {});
