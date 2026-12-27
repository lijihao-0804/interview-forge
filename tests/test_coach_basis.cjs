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
  ["帮我把第146题安排在明天复习","把第146题加入明日学习计划"],
  ["每天目标改成 3 轮","把每日学习目标设置为3轮"],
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

const {entry} = window.ForgeCoachBasis;
const interview = (role,style) => ({kind:"interview",role,style});
const positives = [
  ["请帮我模拟一场嵌入式开发面试，练基础题",interview("嵌入式开发","fundamentals")],
  ["来场数据工程师语音面试",interview("数据工程师","mixed")],
  ["用简历来一次项目深挖，岗位：售后工程师",{kind:"resume",role:"售后工程师"}],
  ["帮我模拟一场 Java 后端的语音面试，重点练八股",interview("Java 后端","fundamentals")],
  ["来一场后端语音面试，重点练八股",interview("后端","fundamentals")],
  ["请开始一次前端开发的模拟面试，项目深挖",interview("前端开发","project")],
  ["语音模拟面试，岗位是数据分析，方向：基础知识",interview("数据分析","fundamentals")],
  ["开始语音面试，练项目深挖，岗位：C++ 开发",interview("C++ 开发","project")],
  ["帮我安排一场人工智能工程师的语音面试",interview("人工智能工程师","mixed")],
  ["模拟面试",interview("","mixed")],
  ["开始一场岗位模拟面试",interview("","mixed")],
  ["打开资料空间",{kind:"library"}],
  ["查看我的资料空间",{kind:"library"}],
  ["上传一份PDF简历",{kind:"resume"}],
  ["根据我的简历做一次项目面试",{kind:"resume"}]
];
const negatives = [
  "帮我准备面试", "面试", "请帮忙设计面试", "开始一场项目面试", "取消语音面试",
  "帮我模拟一场语音面试，岗位：请问", "请帮我写一份语音面试", "来一场模拟面试，岗位是前端，改成后端",
  "语音面试是什么？","举例说明如何做模拟面试","用文字开始项目面试","讲讲模拟面试",
  "开始一场语音面试，算了","别打开资料空间","请解释模拟面试","不要帮我修改面试设置",
  "帮我写一份模拟面试","建议我参加模拟面试","我不想模拟面试","语音面试和线上笔试有什么区别",
  "用 Atlas 深挖缓存设计","读一下仓库，来一场项目面试","根据我的简历给我建议",
  "请来一场语音面试\n然后删除记录","来一场语音面试，岗位是工程师，岗位是设计师",
  "来一场语音面试，项目深挖，基础知识","讲解这个函数","今天的语音面试","语音面试要多久"
];
for (const [raw,expected] of positives) {
  assert.deepEqual(entry(raw),expected,raw);
  for (const negative of ["不要"+raw,"「"+raw+"」",raw+"\n另有要求",raw+"，取消"]) {
    negatives.push(negative);
  }
}
for (const raw of negatives) assert.equal(entry(raw),null,raw);
assert.deepEqual(window.ForgeCoachBasis.withRole("用 Atlas 深挖缓存，岗位：平台开发"),{request:"用 Atlas 深挖缓存",role:"平台开发"});
assert.equal(window.ForgeCoachBasis.withRole("打开 Atlas，重点问缓存"),null);
assert.equal(window.ForgeCoachBasis.withRole("打开 Atlas，岗位是开发，算了"),null);
console.log(JSON.stringify({accepted:positives.length,declined:negatives.length,drafts:cases.length}));
