/*
 * Design reference only: Thesys Open Intelligent UI, src/lib/{library,chess/position}.ts
 * https://github.com/thesysdev/open-intelligent-ui/tree/068982d3135664386641faab7f2c31feebb1969f
 * MIT License, Copyright (c) 2026 Thesys Inc. No third-party source is bundled.
 */
(function (reg) {
  "use strict";

  function integer(raw) {
    if (typeof raw !== "string" || raw.length > 12 || !/^-?\d{1,3}$/.test(raw.trim())) {
      throw new Error("请填写 −999 到 999 的整数。");
    }
    return Number(raw.trim());
  }

  // Typed input has a separate entry point from the four-field view and preset state.
  function localInput(raw, string, search, goal) {
    if (typeof raw !== "string" || raw.length > 160) throw new Error("输入过长，请缩短。");
    if (string) {
      // All supported symbols occupy one UTF-16 code unit, including basic Han characters.
      if (raw.length > 12 || /[^a-zA-Z0-9\u4e00-\u9fff]/.test(raw)) {
        throw new Error("最多 12 个字符，只支持英文字母、数字和基本汉字。");
      }
      return {input:raw, label:raw ? "「" + raw + "」" : "空串"};
    }
    const value = raw.trim();
    const bracketed = value.startsWith("[") && value.endsWith("]");
    const body = bracketed ? value.slice(1,-1).trim() : value;
    if (!body && !(search && bracketed)) throw new Error("请输入数组，用逗号分隔整数。");
    const parts = body ? body.split(/[,，]/) : [];
    if (parts.length > 12) throw new Error("数组最多 12 个整数。");
    const input = parts.map(integer);
    if (search && input.some((n,i) => i && input[i-1] > n)) throw new Error("二分查找需要非降序数组，可含重复值。");
    const target = search ? integer(goal) : undefined;
    return {input, target, label:"[" + input.join(", ") + "]" + (search ? " · 目标 " + target : "")};
  }

  function example(title, intro, samples, trace, targets) {
    const ids = samples.map((_, i) => i + 1);
    const options = [{ label: "样例", key: "sample", values: ids.slice(), initial: 1 }];
    if (targets) {
      options.push({ label: "目标", key: "target", values: targets.slice(), initial: targets[0] });
    }
    function choice(settings, key, values) {
      const field = settings && Object.getOwnPropertyDescriptor(settings, key);
      const value = field && field.value;
      return values.includes(value) ? value : values[0];
    }
    return {
      title, intro, options,
      tryInput(raw, goal) {
        const {input, target, label} = localInput(raw, typeof samples[0] === "string", !!targets, goal);
        // The move-zero trace mutates its working array. Keep the actual input
        // separate for a single optional, explicitly previewed question.
        return {label, input, target, steps:trace(input.slice(), target)};
      },
      build(settings = {}) {
        const sample = samples[choice(settings, "sample", ids) - 1];
        return trace(sample.slice(), targets && choice(settings, "target", targets));
      }
    };
  }

  function cell(value, marks, role) {
    return { text: marks ? value + "·" + marks : String(value), role };
  }

  // #283. Before each read, [0, write) is stable and [write, read) contains only zeros.
  reg.array = example("移动零", "R 读，W 写。怎样把零移到末尾，又让非零数保持原顺序？",
    [[0, 1, 0, 3, 2], [1, 0, 0, -2], [0], [1, 2, 3], [0, 0]],
    function moveZeros(a) {
      const steps = [];
      let write = 0;
      let last = "下标从 0 开始，W 指向下一个非零数的落点。";
      for (let read = 0; read < a.length; read++) {
        const value = a[read];
        steps.push({
          label: "读到 " + value,
          cells: a.map((n, i) => cell(n, (i === read ? "R" : "") + (i === write ? "W" : ""),
            i === read ? "active" : i < write ? "done" : i === write ? "warn" : "plain")),
          note: last + " 已排好 " + write + " 个非零数。",
          question: value === 0 ? "遇到零，W 要跟着 R 前进吗？"
            : read === write ? "两个指针重合，需要交换吗？" : value + " 应该和哪个位置的零交换？"
        });
        if (value === 0) {
          last = "跳过零，只移动 R。";
        } else {
          last = read === write ? "位置正确，两个指针一起前进。"
            : "把 " + value + " 换到下标 " + write + "，零换到下标 " + read + "。";
          [a[write], a[read]] = [a[read], a[write]];
          write++;
        }
      }
      steps.push({
        label: "移动完成",
        cells: a.map(n => cell(n, "", n === 0 ? "muted" : "done")),
        note: last + " 非零数相对顺序不变，末尾有 " + (a.length - write) + " 个零。",
        question: "如果直接把零和末尾元素交换，顺序还一定正确吗？"
      });
      return steps;
    });

  // #3. R is the candidate; previous occurrences left of L cannot shrink the window.
  reg.sliding_window = example("无重复字符的最长子串", "L 是窗口左端，R 是待加入的字符。遇到重复时，L 移到哪里？",
    ["abba", "abcab", "bbbb", "dvdf", "abcde", "", "a"],
    function slidingWindow(s) {
      const steps = [];
      const seen = new Map();
      let left = 0, best = 0, start = 0;
      let last = "从空窗口开始。";
      for (let right = 0; right < s.length; right++) {
        const ch = s[right];
        const prev = seen.get(ch);
        const repeated = prev !== undefined && prev >= left;
        steps.push({
          label: "准备加入 " + ch,
          cells: Array.from(s, (c, i) => cell(c, (i === left ? "L" : "") + (i === right ? "R" : ""),
            i === right ? "active" : i === prev && repeated ? "warn"
              : i < left ? "muted" : i < right ? "done" : "plain")),
          note: "当前窗口 [" + left + ", " + right + ") " +
            (right === left ? "为空" : "是「" + s.slice(left, right) + "」") +
            "，最长 " + best + "。" + (repeated ? "候选 " + ch + " 在窗口内重复。" :
              prev === undefined ? "候选 " + ch + " 首次出现。" : "之前的 " + ch + " 已在窗口外。"),
          question: repeated ? "上一个 " + ch + " 在下标 " + prev + "，L 最少要移到哪里？"
            : prev !== undefined ? "之前的 " + ch + " 已在窗口外，L 要往回走吗？"
              : "加入 " + ch + " 后，最长长度会变吗？"
        });
        if (repeated) {
          left = prev + 1;
          last = "加入最后一个 " + ch + " 时，越过旧的 " + ch + "，L 移到下标 " + left + "。";
        } else {
          last = prev === undefined ? "加入最后一个 " + ch + " 时未重复，L 不动。"
            : "加入最后一个 " + ch + " 时，旧的 " + ch + " 在窗口外，L 不回退。";
        }
        seen.set(ch, right);
        if (right - left + 1 > best) {
          best = right - left + 1;
          start = left;
        }
      }
      steps.push({
        label: "最长长度 " + best,
        cells: s ? Array.from(s, (ch, i) => cell(ch, "",
          i >= start && i < start + best ? "done" : "muted")) : [cell("空串", "", "muted")],
        note: s ? last + " 标出最早的最长子串「" + s.slice(start, start + best) + "」。"
          : "空串没有待加入的字符，最长长度为 0。",
        question: s ? "为什么最后一个窗口不一定最长？" : "加入第一个字符后，最长长度是多少？"
      });
      return steps;
    });

  // #704. Inclusive endpoints. Empty and repeated-value arrays are explicit extensions.
  reg.binary_search = example("二分查找", "L 和 R 都算在查找范围内，M 是中点。每次比较能排除哪些数？",
    [[1, 3, 5, 7, 9], [7], [1, 3, 7, 9], [], [1, 3, 3, 3, 7]],
    function binarySearch(a, target) {
      const steps = [];
      let left = 0, right = a.length - 1, found = -1;
      const extended = !a.length || new Set(a).size !== a.length;
      const prefix = extended ? "扩展示例。" : "";
      let last = "下标从 0 开始。";
      while (left <= right) {
        const mid = left + Math.floor((right - left) / 2);
        const value = a[mid];
        steps.push({
          label: "找 " + target + " · 中点 " + mid,
          cells: a.map((n, i) => cell(n,
            (i === left ? "L" : "") + (i === mid ? "M" : "") + (i === right ? "R" : ""),
            i === mid ? "active" : i < left || i > right ? "muted" : "plain")),
          note: prefix + last + " 范围 [" + left + ", " + right + "]，中点值为 " + value + "。",
          question: value === target ? "命中时返回中点下标，还是中点值？"
            : left === right ? "只剩一个数且不匹配，还要继续找吗？"
              : "比较 " + value + " 和 " + target + " 后，哪个边界要越过 M？"
        });
        if (value === target) {
          found = mid;
          last = "中点命中目标 " + target + "。";
          break;
        }
        if (value < target) {
          left = mid + 1;
          last = value + " 小于 " + target + "，L 移到 " + left + "。";
        } else {
          right = mid - 1;
          last = value + " 大于 " + target + "，R 移到 " + right + "。";
        }
      }
      steps.push({
        label: "返回 " + found,
        cells: a.length ? a.map((n, i) => cell(n, "", i === found ? "done" : "muted"))
          : [cell("空数组", "", "muted")],
        note: !a.length ? "扩展示例。L 为 0，R 为 -1，没有可比较的元素。"
          : prefix + last + (found < 0 ? " L 大于 R，找不到 " + target + "。"
          : extended ? " 重复值允许返回任一命中下标。" : " 返回下标 " + found + "。"),
        question: !a.length ? "为什么空数组不用取中点？"
          : extended && found >= 0 ? "若要找最左边的目标，命中后还要查哪一侧？"
            : "如果 L 等于 R 时就停，会漏掉哪个位置？"
      });
      return steps;
    }, [7, 1, 3, 4, 9]);
})(window.ForgeTeachingExamples = window.ForgeTeachingExamples || {});
