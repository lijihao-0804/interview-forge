"use strict";
const assert = require("node:assert/strict");
global.window = {};
require("../assets/coach-basis.js");
const {suggest} = window.ForgeCoachBasis;
const cases = [
  ["你能看看我最近一周学得如何吗？我今天能练半小时。", "请解读我的近7天学习画像，可用30分钟"],
  ["帮我分析一下我近30天的学习表现，今天能练45分钟", "请解读我的近30天学习画像，可用45分钟"],
  ["请看一下我的第23题进度，再出道同类变式题。", "请查询我的第23题进度"],
  ["请把第23题加入明日学习计划。","把第23题加入明日学习计划"],
  ["将第8题标记为薄弱。","将第8题标记为薄弱"],
  ["请将每日学习目标设置为5轮","将每日学习目标设置为5轮"],
  ["麻烦你同步LeetCode","同步LeetCode"]
];
for (const [message, expected] of cases) {
  assert.equal(suggest(message)?.draft,expected);
  assert.equal(suggest(expected),null);
  for (const negative of ["不要"+message,"示例："+message,"「"+message+"」",
        message+"\n还有别的要求",message+"，算了",message+"再帮我改成10轮","> "+message]) {
    assert.equal(suggest(negative),null);
  }
}
for (const negative of ["帮我看看他近7天的学习进度", "帮我分析我的近7天学习表现，能用1441分钟",
    "请将每日学习目标设置为99轮", "请把第01题加入明日学习计划。", "拒绝读取我的画像",
    "请把第23题加入明日学习计划\n", "为什么把第23题加入明日学习计划？"]) assert.equal(suggest(negative),null);
console.log("Draft-only learning requests + refusal cases passed");
