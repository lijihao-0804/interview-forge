// Run with node tests/test_coach_components.cjs. No HTTP or model calls.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const vm = require("node:vm");
const assets = path.resolve(__dirname, "../assets");
let expire;
const window = {
  preactSignalsCore:require(path.join(assets,"vendor/preact-signals-core-1.15.0.min.js")),
  setTimeout(callback, time) {assert.equal(time,4000); expire=callback; return 1;},
  clearTimeout() {expire=null;}
};
const sandbox = {window,AbortController,URLSearchParams};
for (const mod of ["coach-components","coach-motion","coach-interactive"]) {
  vm.runInNewContext(fs.readFileSync(path.join(assets,mod+".js"),"utf8"),sandbox);
}
const {blocks, parseReceipt, resolve} = window.ForgeInteractive;
const valid = parts => !!blocks({v:1,blocks:parts},["array","binary_search"]);
const seq = {type:"sequence",title:"处理顺序",items:["甲","乙"],active:1};
const bar = {type:"bars",title:"温度",labels:["甲","乙"],values:[-3,0]};
const sample = {type:"example",kind:"binary_search",input:[],target:0};
const table = {type:"table",title:"清单",columns:["a","b"],rows:[[1,"🧮"]]};
assert.ok(valid([sample,seq,bar,table]));
assert.ok(valid([seq,seq]));
assert.ok(!valid([{...bar,labels:["é","e\u0301"]}]));
assert.ok(!valid([{...table,columns:["é","e\u0301"]}]));
assert.ok(!valid([{type:"graph",title:"路径",nodes:["é","e\u0301"],edges:[[0,1,3]],start:0,
  steps:[{node:0,distances:[0,3],parents:[null,0]},{node:1,distances:[0,3],parents:[null,0]}]}]));
for (const bad of [null,{...seq,active:true},{...bar,values:[-1,1.2]},
    {...seq,items:["a","x".repeat(33)]},{...bar,labels:["a","a"]},
    {...table,rows:[[1]]},{...table,action:1},{...table,columns:["x","x"]},
    {...sample,code:"js"},{type:"animation",problem_id:1.2}]) {
  assert.ok(!valid([seq,bad,bar]));
}
for (const text of [""," trailing","x\n","https://example.org","[x][ref]","onclick=alert(1)",
  "例子.com","example。org","实测．net","javascript：foo","[x]：文本",
  "alert(1)","document.cookie","<div>","\x60", "a\u034fb","a\u2028b","a\u200bb","［［ui:］］"]) {
  assert.ok(!valid([table,{...seq,title:text}]),JSON.stringify(text));
}
assert.ok(valid([{...seq,title:"𠮷".repeat(48)}]));
assert.ok(valid([{...seq,title:"DP：A 到 B"}]));
assert.ok(!valid([{...seq,title:"𠮷".repeat(49)}]));
assert.ok(!valid([sample,{type:"animation",problem_id:146}]));
const graph = {type:"graph",title:"路径",nodes:["A","B","C","D"],start:2,
  edges:[[2,1,0],[2,0,0],[1,0,0],[0,1,0]],
  steps:[2,0,1].map(node=>({node,distances:[0,0,0,null],parents:[2,2,null,null]}))};
const frame = {caption:"取出",cells:[0],active:0};
const trace = {type:"trace",title:"模拟",frames:[frame,{caption:"加入",cells:["甲",-2,0],active:1}]};
assert.ok(valid([bar,graph,seq,table]));
assert.ok(valid([trace,seq]));
for (const bad of [{...graph,steps:graph.steps.slice(0,2)},
  {...graph,steps:[graph.steps[0],graph.steps[2],graph.steps[1]]},
  {...graph,edges:[...graph.edges,[1,0,3]]},{...graph,edges:[[1,1,0]]},
  {...graph,steps:graph.steps.map(s=>({...s,distances:[0,0,0,0]}))},
  {...graph,steps:graph.steps.map(s=>({...s,parents:[2,2,false,null]}))},
  {...graph,nodes:["A","B","C","A"]},{...graph,start:true},{...graph,steps:undefined},
  {...trace,frames:[frame]}, {...trace,frames:[frame,{...frame,active:1}]},
  {...trace,frames:[frame,{...frame,cells:[true]}]}, {...trace,frames:[frame,{...frame,cells:["a".repeat(25)]}]},
  {...trace,frames:[frame,{...frame,caption:"<script>"}]}]) assert.ok(!valid([seq,bad]));
for (const demo of [sample,graph,trace,{type:"animation",problem_id:146}]) {
  assert.ok(!valid([trace,seq,demo]));
  assert.ok(!valid([demo,graph]));
}
assert.ok(!valid(Array(5).fill(bar)));
const large = {...table,columns:[..."abcde"],rows:Array(8).fill(Array(5).fill('"'.repeat(64)))};
assert.ok(!valid(Array(4).fill(large)));
const boundary = Array.from({length:4},()=>({...large,
  rows:Array.from({length:8},()=>Array(5).fill("𠮷".repeat(64)))}));
const size = () => [...JSON.stringify({v:1,blocks:boundary})].length;
let extra = 12280-size();
for (const b of boundary) for (const row of b.rows) for (let i=0;i<row.length;i++) {
  const add = Math.min(extra,64);
  row[i] = '"'.repeat(add)+"𠮷".repeat(64-add);
  extra -= add;
}
assert.equal(size(),12280);
assert.ok(valid(boundary));
boundary[3].title += "题";
assert.equal(size(),12281);
assert.ok(!valid(boundary));
const float = '{"body":"ok","amount":1.0,"interactive_view":{"v":1,"blocks":[{"type":"bars","title":"t","labels":["A"],"values":[1.0]}]}}';
const parsed = parseReceipt(float);
assert.equal(parsed.body,"ok");
assert.equal(parsed.amount,1);
if (JSON.parse("1.0",(_,v,ctx)=>ctx?.source)) assert.equal(parsed.interactive_view,undefined);

(async () => {
  sandbox.fetch = (_, {signal})=>new Promise((_,reject)=>signal.addEventListener("abort",reject));
  const slow = resolve(146);
  expire();
  assert.equal(await slow,null);
  assert.equal(expire,null);
  sandbox.fetch = async ()=>({ok:true,json:async ()=>JSON.parse(fs.readFileSync(path.join(assets,"coach-animations.json"),"utf8"))});
  assert.equal(await resolve(999999),null);
  assert.match((await resolve(146)).src,/mode=0146/);
  console.log("Combined view, strict labels, numeric tokens, timeout and catalog recovery passed");
})().catch(err=>{console.error(err);process.exitCode=1;});
