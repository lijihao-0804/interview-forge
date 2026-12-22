// Registry and local replay design inspired by Thesys Open Intelligent UI (MIT,
// Copyright (c) 2026 Thesys Inc.). Original examples, no upstream code bundled.
// https://github.com/thesysdev/open-intelligent-ui/tree/068982d3135664386641faab7f2c31feebb1969f/src/lib
(function (reg) {
  "use strict";

  // Nodes keep their indices across frames. Displayed values need not equal indices.
  const sequence = (items) => "[" + items.join(", ") + "]";

  reg.linked_list = {
    title: "反转链表",
    intro: "把 1 → 2 → 3 的第一条边反过来，怎样才能找回节点 2？",
    options: [{label: "链表例题", key: "list", values: [0, 1, 2], initial: 0}],
    build(settings = {}) {
      if (settings.list === 1) return mergeSteps();
      if (settings.list === 2) return circleSteps();
      const code = [
        "prev, cur = None, head",
        "while cur:",
        "    saved = cur.next",
        "    cur.next = prev",
        "    prev, cur = cur, saved",
        "return prev",
      ];
      const next = [1, 2, null];
      const name = (i) => i === null ? "∅" : String(i + 1);
      const steps = [];
      let prev = null;
      let cur = 0;

      function record(line, label, note, question, saved = null) {
        const cells = next.map((target, i) => ({
          text: name(i) + " → " + name(target),
          role: i === cur ? "active" : i === saved ? "warn" : i < (cur ?? next.length) ? "done" : "plain",
        }));
        const links = next.flatMap((target, i) => target === null ? [] : [[i, target]]);
        steps.push({ label, cells, links, line, code: code.slice(), question,
          note: `prev = ${name(prev)}，cur = ${name(cur)}。${note}` });
      }

      record(1, "找到原表头", "箭头表示 next，∅ 表示空指针。", "改写 cur.next 前，先保存哪个节点？");
      while (cur !== null) {
        const saved = next[cur];
        record(3, "保存后继 " + name(saved),
          saved === null ? "已到尾节点，saved 为空。" : `saved 指向 ${name(saved)}，后半段仍可找到。`,
          `节点 ${name(cur)} 的新 next 应指向哪里？`, saved);
        next[cur] = prev;
        record(4, "改写节点 " + name(cur) + " 的指针",
          `现在 ${name(cur)} → ${name(prev)}，saved 仍是 ${name(saved)}。`,
          "如果沿改写后的 next 前进，会走到哪里？", saved);
        prev = cur;
        cur = saved;
        record(5, "移动两个指针", "prev 是已反转部分的表头，cur 是未处理部分的表头。",
          cur === null ? "循环结束后，哪个指针还指向新表头？" : "下一轮要保存哪个后继？");
      }
      const order = [];
      for (let p = prev; p !== null; p = next[p]) order.push(name(p));
      record(6, "返回新表头 " + name(prev), "沿 next 得到 " + order.join(" → ") + " → ∅。",
        "若输入只有一个节点，哪一步会让 cur 变空？");
      return steps;
    },
  };

  reg.tree = {
    title: "二叉树中序遍历",
    intro: "先沿左边走到底。遇到没有左孩子的节点，怎样找回还没访问的祖先？",
    options: [{label: "遍历方式", key: "recursive", values: [0, 1], initial: 0}],
    build(settings = {}) {
      if (settings.recursive === 1) return recursiveTreeSteps();
      const code = [
        "stack, out, cur = [], [], root",
        "while cur or stack:",
        "    while cur:",
        "        stack.append(cur)",
        "        cur = cur.left",
        "    node = stack.pop()",
        "    out.append(node.val)",
        "    cur = node.right",
        "return out",
      ];
      // [left, right] child indices, with node values 1 through 5.
      const children = [[1, 2], [null, 3], [4, null], [null, null], [null, null]];
      const names = ["1 · 根"];
      const edges = [];
      children.forEach((pair, parent) => pair.forEach((child, side) => {
        if (child === null) return;
        names[child] = `${child + 1} · ${parent + 1}${side === 0 ? "左" : "右"}`;
        edges.push([parent, child]);
      }));
      const steps = [];
      const stack = [];
      const out = [];
      let cur = 0;

      function record(line, focus, label, note, question) {
        const cells = names.map((text, i) => ({
          text,
          role: i === focus ? "active" : out.includes(i + 1) ? "done" : stack.includes(i) ? "muted" : "plain",
        }));
        steps.push({ label, cells, code: code.slice(), line, question,
          links: edges.map((edge) => edge.slice()),
          note: `${note} 栈 ${sequence(stack.map((i) => i + 1))}，输出 ${sequence(out)}。` });
      }

      record(1, cur, "从根节点出发", "按左子树、根、右子树访问，栈顶在右端。", "先入栈的节点会先输出吗？");
      while (cur !== null || stack.length) {
        while (cur !== null) {
          stack.push(cur);
          const parent = cur;
          cur = children[parent][0];
          record(5, parent, "压入 " + (parent + 1),
            cur === null ? "左孩子为空。" : `转向左孩子 ${cur + 1}。`,
            cur === null ? "现在该弹出哪个节点？" : "下一步要压入谁？");
        }
        const node = stack.pop();
        out.push(node + 1);
        record(7, node, "弹出并访问 " + (node + 1), "左子树已遍历完，当前节点进入输出。",
          "这个节点有右孩子吗？");
        cur = children[node][1];
        record(8, cur, cur === null ? "右孩子为空" : "转向右孩子 " + (cur + 1),
          cur === null ? "检查栈中是否还有等待访问的节点。" : "先处理这棵右子树的左侧。",
          cur !== null ? "接下来先压入谁？" : stack.length ? "下一个出栈的是谁？" : "两个循环条件还成立吗？");
      }
      record(9, null, "遍历完成", "当前指针和栈都已空。", "这棵树的中序结果为什么没有按数值递增？");
      return steps;
    },
  };

  reg.graph = {
    title: "课程表与拓扑排序",
    intro: "箭头从先修课指向后续课。给课程 1 再加一门先修课 3，还能修完全部课程吗？",
    options: [
      {label: "图算法", key: "walk", values: [0, 1, 2], initial: 0},
      {label: "加边 3 → 1", key: "cycle", values: [0, 1], initial: 0}
    ],
    build(settings = {}) {
      if (settings.walk === 1) return traversalSteps("bfs");
      if (settings.walk === 2) return traversalSteps("dfs");
      const code = [
        "q = deque(i for i in range(n) if deg[i] == 0)",
        "order = []",
        "while q:",
        "    u = q.popleft()",
        "    order.append(u)",
        "    for v in adj[u]:",
        "        deg[v] -= 1",
        "        if deg[v] == 0:",
        "            q.append(v)",
        "return len(order) == n",
      ];
      const adj = [[1, 2], [3], [3], [4], []];
      if (settings.cycle === 1) adj[3].push(1);
      const degree = adj.map(() => 0);
      for (const targets of adj) for (const v of targets) degree[v]++;
      const queue = adj.map((_, i) => i).filter((i) => degree[i] === 0);
      const order = [];
      const steps = [];

      function record(line, label, note, question, finished = false) {
        const links = [];
        const cells = adj.map((targets, i) => {
          const done = order.includes(i);
          if (!done) for (const v of targets) links.push([i, v]);
          return {
            text: `课 ${i} · ${done ? "已修" : "入度 " + degree[i]}`,
            role: done ? "done" : finished ? "warn" : degree[i] === 0 ? "active" : "plain",
          };
        });
        steps.push({ label, cells, links, code: code.slice(), line, question,
          note: `${note} 待修队列 ${sequence(queue)}，已修 ${sequence(order)}。` });
      }

      record(2, "找出入度为零的课", "入度表示尚未修完的先修课数量。", "修完课 0 后，哪些课能入队？");
      while (queue.length) {
        const u = queue.shift();
        order.push(u);
        const changes = [];
        for (const v of adj[u]) {
          degree[v]--;
          changes.push(`课 ${v} 的入度从 ${degree[v] + 1} 降到 ${degree[v]}`);
          if (degree[v] === 0) queue.push(v);
        }
        record(3, "修完课 " + u, changes.length ? changes.join("，") + "。" : "没有后续课需要更新。",
          queue.length ? "按先进先出，接下来修哪门课？" : "队列已空，已修数量等于课程总数吗？");
      }
      const complete = order.length === adj.length;
      record(10, complete ? "可以修完 · true" : "存在环 · false",
        complete ? "所有课程都已出队，这是一种合法的拓扑顺序。"
          : "课 1 和课 3 互为先修课。课 4 等待课 3，本身不在环上。",
        complete ? "交换课 1 和课 2 的顺序，仍能满足先修关系吗？" : "只删除 3 → 4，能让所有课程都修完吗？", true);
      return steps;
    },
  };

  function mergeSteps() {
    const next = [null, 2, null];
    const steps = [];

    function record(label, roles, note, question) {
      const cells = next.map((target, i) => ({
        text: (i + 1) + " → " + (target === null ? "∅" : target + 1),
        role: roles[i],
      }));
      const links = next.flatMap((target, i) => target === null ? [] : [[i, target]]);
      steps.push({ label, cells, links, note, question });
    }

    record("比较两个表头", ["active", "active", "plain"],
      "甲表只有节点 1，乙表是 2 → 3。两条链表都已按升序排列。",
      "只看表头 1 和 2，哪个节点应该排在最前面？");
    record("选出新表头 1", ["done", "active", "plain"],
      "1 比 2 小，先取出节点 1。它的 next 为空，甲表已经取完。",
      "乙表还剩 2 → 3。要接上这一整段，只需改哪个指针？");
    next[0] = 1;
    record("接上剩余链表", ["done", "done", "done"],
      "让节点 1 的 next 指向 2，保留原来的 2 → 3。合并结果是 1 → 2 → 3 → ∅。",
      "如果乙表还有更多节点，为什么仍然只需改这一个指针？");
    return steps;
  }

  function circleSteps() {
    const next = [1, 2, 1];
    const code = [
      "slow = fast = head",
      "while fast and fast.next:",
      "    slow = slow.next",
      "    fast = fast.next.next",
      "    if slow is fast:",
      "        return True",
      "return False",
    ];
    const steps = [];
    let slow = 0, fast = 0;

    function record(line, label, detail, question, met = false) {
      const cells = next.map((to, i) => ({
        text: `${i + 1} → ${to + 1}`,
        role: i === slow ? (met ? "done" : "active") : i === fast ? "warn" : "plain",
      }));
      const links = next.map((to, i) => [i, to]);
      const note = `慢指针在 ${slow + 1}，快指针在 ${fast + 1}。${detail}`;
      steps.push({ label, cells, links, note, question, code: code.slice(), line });
    }

    record(1, "从节点 1 出发", "起点重合不能判环，先移动再比较。",
      "慢指针走一步，快指针走两步，各自会到哪里？");
    do {
      const from = fast;
      slow = next[slow];
      fast = next[next[fast]];
      const path = `快指针走了 ${from + 1} → ${next[from] + 1} → ${fast + 1}。`;
      if (slow === fast) {
        record(6, `在节点 ${slow + 1} 相遇 · 有环`, path + "两者指向同一个节点，返回 True。",
          "从表头出发，最先进入环的节点和相遇点一样吗？", true);
      } else {
        record(5, "第一轮 · 尚未相遇", path, "快指针再走两步，会和慢指针在哪个节点相遇？");
      }
    } while (slow !== fast);
    return steps;
  }

  function recursiveTreeSteps() {
    const code = [
      "out = []",
      "def visit(node):",
      "    if node is None:",
      "        return",
      "    visit(node.left)",
      "    out.append(node.val)",
      "    visit(node.right)",
      "    return",
      "visit(root)",
      "return out",
    ];
    // Match the five fixed SVG slots of reg.tree. Null calls have no vertex.
    const children = [[1, 2], [null, 3], [4, null], [null, null], [null, null]];
    const names = ["1 · 根"];
    const edges = [];
    children.forEach((pair, parent) => pair.forEach((child, side) => {
      if (child === null) return;
      names[child] = `${child + 1} · ${parent + 1}${side === 0 ? "左" : "右"}`;
      edges.push([parent, child]);
    }));
    const steps = [], stack = [], out = [];

    function record(line, label, note, question) {
      const cells = names.map((text, i) => ({
        text,
        role: i + 1 === stack.at(-1) ? "active" : out.includes(i + 1) ? "done"
          : stack.includes(i + 1) ? "muted" : "plain",
      }));
      steps.push({ label, cells, links: edges.map(edge => edge.slice()), code: code.slice(),
        line, question, note: `${note} 调用栈 [${stack.join(", ")}]，输出 [${out.join(", ")}]。` });
    }

    function visit(i, line) {
      const parent = stack.at(-1);
      const left = line === 5;
      const side = left ? "左" : "右";
      const resume = left ? `下一步该访问哪个节点？` : `节点 ${parent} 的调用还剩哪一步？`;
      if (i === null) {
        record(4, `${parent} 的${side}孩子为空`, `空调用直接返回到节点 ${parent}，不写入输出。`, resume);
        return;
      }
      const value = i + 1;
      stack.push(value);
      record(line, `进入节点 ${value}`, parent === undefined
        ? "从根开始，按左子树、根、右子树的顺序访问。调用栈右端是栈顶。"
        : `节点 ${parent} 暂停，先遍历它的${side}子树。`,
      `节点 ${value} 有左孩子吗？`);
      visit(children[i][0], 5);
      out.push(value);
      record(6, `访问节点 ${value}`, "左子树已处理完，写入当前值。这个调用仍在栈中。",
        `接下来要进入节点 ${value} 的哪一侧？`);
      visit(children[i][1], 7);
      stack.pop();
      if (parent === undefined) {
        record(8, "根节点返回", "整棵树已经遍历完，最后一个 visit 调用出栈。", "现在输出里有几个值？");
      } else {
        record(8, `从 ${value} 回溯到 ${parent}`, `节点 ${parent} 的${side}子树已处理完，恢复它的调用。`, resume);
      }
    }

    visit(0, 9);
    record(10, "返回中序序列", "每个节点恰好在左子树返回后、右子树开始前输出一次。",
      "如果把写入输出移到两次递归之前，最先输出的节点会是谁？");
    return steps;
  }

  function traversalSteps(method) {
    if (method !== "bfs" && method !== "dfs") return [];
    const bfs = method === "bfs";
    const adj = [[1, 2], [3], [3], [4], []];
    const edges = adj.flatMap((targets, u) => targets.map(v => [u, v]));
    const steps = [], pending = [], order = [];
    const seen = new Set();
    const container = bfs ? "队列" : "栈";
    const take = bfs ? "从左端出队" : "从右端出栈";

    function show(current, label, explanation, question) {
      const cells = adj.map((_, i) => {
        const position = order.indexOf(i);
        const [detail, role] = i === current ? ["当前", "active"]
          : position >= 0 ? ["第" + (position + 1) + "个", "done"]
          : seen.has(i) ? [bfs ? "在队" : "在栈", "warn"] : ["未见", "plain"];
        return { text: `课 ${i} · ${detail}`, role };
      });
      const note = `${explanation} ${container} [${pending.join(", ")}]，访问序 [${order.join(", ")}]。`;
      steps.push({ label, note, question, cells, links: edges.map(edge => edge.slice()) });
    }

    for (const start of adj.keys()) {
      if (seen.has(start)) continue;
      pending.push(start);
      seen.add(start);
      show(null, (bfs ? "广度优先 BFS" : "深度优先 DFS") + " · 从课 " + start + " 出发",
        bfs ? "队列先进先出，邻居按编号从小到大入队。" : "栈后进先出，先压大编号，让小编号先出栈。",
        "访问课 0 后，课 1 和课 2 在" + container + "里怎样排列？");
      while (pending.length) {
        const u = bfs ? pending.shift() : pending.pop();
        order.push(u);
        const changes = [];
        for (const v of bfs ? adj[u] : adj[u].slice().reverse()) {
          if (seen.has(v)) {
            changes.push(`课 ${v} 已发现，跳过`);
            continue;
          }
          seen.add(v);
          pending.push(v);
          changes.push(`课 ${v} ${bfs ? "入队" : "入栈"}`);
        }
        show(u, `访问课 ${u}`, changes.length ? changes.join("，") + "。" : "这门课没有后继。",
          pending.length ? `${take}，下一个访问谁？` : "所有节点都访问过了，先修课也都排在前面吗？");
      }
    }

    const conflict = edges.find(([u, v]) => order.indexOf(u) > order.indexOf(v));
    show(null, "对照拓扑序", conflict
      ? `课 ${conflict[0]} 应先于课 ${conflict[1]}，这次 DFS 访问序违反了这条边。`
      : "这次 BFS 访问序恰好是拓扑序。遍历按发现顺序入队，拓扑排序要等所有先修课完成才能入队。",
      conflict ? "课 1 和课 2 都指向课 3，拓扑排序何时才能让课 3 入队？"
        : "访问课 1 后，课 3 已入队。它还缺哪门先修课？");
    return steps;
  }
})(window.ForgeTeachingExamples = window.ForgeTeachingExamples || {});
