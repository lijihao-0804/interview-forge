// Real Chrome against the local page, with synthetic SSE and runner receipts.
const assert = require("node:assert/strict");
const path = require("node:path");
const {crc32} = require("node:zlib");

module.exports = async function study(ctx, origin, width, shots, errors, writes, session) {
  const page = await ctx.newPage();
  page.setDefaultTimeout(4800);
  page.on("pageerror", error => errors.push(error.message));
  const base = origin + "/api/chat/sessions/" + session.id;
  const rows = [], streams = [], runs = [];
  const by = id => page.locator("#"+id);
  const source = by("labSource"), lab = by("codeLab"), mark = page.locator(".coach-line");
  const shot = async name => {
    assert.ok(await page.evaluate(() => [document.documentElement, ...document.querySelectorAll(
      ".composer,.messages,#codeLab,.lab-scroll,#labResult,#labDiff")].every(el => el.scrollWidth <= el.clientWidth+1)),
    "overflow in " + name);
    if (shots) await page.screenshot({path:path.join(shots,name+"-"+width+".png")});
  };
  const frame = (name,data) => "event: " + name + "\ndata: " + JSON.stringify(data) + "\n\n";
  const view = {v:1,kind:"lru_cache",example_id:"lru_cache-v1",problem_id:146};
  const usage = {backend:"agenthub"};
  let bad = "", busy = false, hold = false, interrupted = false;
  await page.route(base+"/requests/*", route => route.fulfill({json:{status:"retryable",resume_only:true}}));
  const held = [], traceRecords = [];
  await page.route(base+"/messages", route => route.fulfill({json:{session,items:rows}}));
  await page.route(base+"/stream", route => {
    const data = route.request().postDataJSON();
    streams.push(data);
    if (interrupted) return route.fulfill({contentType:"text/event-stream",
      body:frame("error",{code:"coach_recover",message:"合成断线"})});
    const id = String(streams.length);
    const done = {usage,message_id:id};
    const step = data.teaching_step;
    if (step === "demo") done.teaching_view = view;
    if (data.practice_source) {
      done.code_annotation = {v:1,line:bad === "blank" ? 2 : 3,category:"boundary"};
      if (bad === "foreign") done.message_id = "wrong";
    }
    const reply = data.practice_source ? "静态走查，未运行代码。\n\n当输入为 1 时，第三行会多输出 1。试着检查加法的位置。" :
      "写入新键之前，先判断缓存是否已满。";
    rows.push({role:"user",session_id:session.id,content:data.message,metadata:{teaching_step:step}},
      {role:"assistant",session_id:session.id,content:reply,metadata:{stream_message_id:id,usage,teaching_view:done.teaching_view}});
    return route.fulfill({contentType:"text/event-stream",body:frame("message.start",{session_id:session.id,message_id:id})+
      frame("message.delta",{delta:reply})+frame("message.done",done)});
  });
  await page.route(origin+"/api/practice/run", async route => {
    runs.push(route.request().postDataJSON());
    const tag = runs.at(-1).code.match(/@@IF_PYTRACE_1:[a-f0-9]{32}:/);
    let stderr = "";
    if (tag) {
      const body = JSON.stringify([[1,[]],[3,[["n",1],["s","<b>literal</b>"]]]]);
      stderr = "\n" + tag[0] + crc32(body).toString(16).padStart(8,"0") + ":" + body + "\n";
      traceRecords.push(stderr);
    }
    if (hold) await new Promise(resolve => held.shift()(resolve));
    if (busy) return route.fulfill({status:429,json:{error:"busy"}});
    return route.fulfill({json:{status:"ok",stdout:"2\n",stderr,run_time_ms:12}});
  });
  const send = async question => {
    const n = streams.length;
    await by("messageInput").fill(question);
    await by("send").click();
    await page.locator("#send:enabled").waitFor();
    assert.equal(streams.length, n+1);
    return streams[n];
  };
  const topic = async problem_id => {
    await page.evaluate(problem_id => window.dispatchEvent(new MessageEvent("message",{source:window.parent,origin:location.origin,
      data:{type:"interviewforge:page-context",context:{problem_id,page_type:"problem",path:"/example"}}})), problem_id);
  };
  const noStorage = () => page.evaluate(() => !/synthetic_code|stdin_private|expected_private|code_annotation/.test(
    JSON.stringify([localStorage,sessionStorage])));
  await page.goto(origin+"/pages/ai-assistant.html");
  await by("messageInput").fill("给我一点提示");
  const level = by("coachLevel");
  await level.selectOption("solution");
  await topic(146);
  assert.equal(await level.inputValue(),"");
  for (const step of ["orient","key","demo","attempt","feedback","transfer","solution"]) {
    await level.selectOption(step);
    if (step === "key") await shot("hints");
    const data = await send("我想先检查容量，再更新缓存的位置。");
    assert.equal(data.study_mode,"hint");
    assert.equal(data.teaching_step,step);
    assert.ok(!("presentation" in data));
    assert.equal(await level.inputValue(),"");
  }
  assert.equal((await send("还有什么细节？")).teaching_step,undefined);
  assert.equal(await page.locator(".coach-level-tag").count(),7);
  assert.equal(await page.locator(".teach-reply").count(),1);
  assert.match(await page.locator(".teach-reply").innerText(),/公共示例，参数可能不同/);
  await page.reload();
  await by("messageInput").fill("检查这段代码");
  assert.equal(await page.locator(".coach-level-tag").count(),7);
  await by("openCodeLab").click();
  const original = "n = int(input())  # synthetic_code\n\nprint(n + 1)  \n";
  await source.fill("x\n".repeat(201));
  await by("labUse").click();
  assert.match(await by("labFeedback").innerText(),/200 行/);
  await source.fill(original);
  await by("labStdin").fill("stdin_private");
  await by("labExpected").fill("expected_private");
  await by("labUse").click();
  await by("detachCode").click();
  assert.ok(!("practice_snapshot" in await send("只讲思路")));
  await by("openCodeLab").click();
  await by("labUse").click();
  const data = await send("输入最小值时，为什么会多 1？");
  assert.equal(data.practice_source,"editor");
  assert.equal(data.practice_snapshot,original);
  assert.ok(!/stdin_private|expected_private/.test(JSON.stringify(data)));
  assert.equal(await by("editorState").innerText(),"未附代码");
  assert.equal(runs.length,0);
  assert.ok(await noStorage());
  assert.equal(await mark.count(),1);
  await mark.scrollIntoViewIfNeeded();
  await shot("annotation");
  await mark.click();
  const selected = () => source.evaluate(el => el.value.slice(el.selectionStart,el.selectionEnd));
  assert.equal(await selected(),"print(n + 1)  ");
  await by("labStdin").fill("1");
  await by("labExpected").fill("1");
  assert.equal(await by("labTrace").isChecked(),false);
  await by("labRun").click();
  await page.getByText("首处差异在第 1 行").waitFor();
  assert.deepEqual(runs,[{language:"python",code:original,stdin:"1"}]);
  await shot("verify");
  await source.fill("# 注释\n"+original);
  assert.equal(await mark.count(),0);
  assert.equal(await by("labResult").innerText(),"");
  await page.locator("#labChanges summary").click();
  assert.equal(await page.locator("#labDiff pre").count(),1);
  assert.match(await by("labDiff").innerText(),/修改后 \+ 1/);
  await source.fill(original.slice(original.indexOf("\n")+1));
  assert.equal(await page.locator("#labDiff pre").count(),1);
  assert.match(await by("labDiff").innerText(),/修改前 − 1/);
  await source.fill(original.replace("n + 1","n"));
  assert.equal(await page.locator("#labDiff pre").count(),2);
  await shot("changes");
  await by("labLanguage").selectOption("java");
  assert.ok(await by("labTraceOptions").isHidden());
  const java = "class Main { public static void main(String[] args) { System.out.println(2); } }";
  await source.fill(java);
  await by("labExpected").fill("2");
  await by("labRun").click();
  await page.getByText("这个用例与期望输出一致。").waitFor();
  assert.deepEqual(runs.at(-1),{language:"java",code:java,stdin:"1"});
  busy = true;
  await by("labRun").click();
  await page.getByText("沙箱忙，请稍后手动重试。").waitFor();
  assert.equal(runs.length,3);
  await by("labLanguage").selectOption("python");
  await source.fill(original);
  await by("labTrace").check();
  const cleared = async () => {
    const record = traceRecords.at(-1);
    assert.ok(record);
    assert.deepEqual(await page.evaluate(([record,source]) => window.ForgePythonTrace.parse(record,source).frames,
      [record,original]),[]);
  };
  await by("labRun").click();
  await page.getByText("沙箱忙，请稍后手动重试。").waitFor();
  await cleared();
  busy = false;
  hold = true;
  const launch = async () => {
    const req = new Promise(resolve => held.push(resolve));
    await by("labRun").click();
    return req;
  };
  const releaseFirst = await launch();
  await source.fill("print(0)");
  await cleared();
  await source.fill(original);
  const releaseNext = await launch();
  releaseFirst();
  releaseNext();
  hold = false;
  await by("labTimeline").waitFor();
  assert.equal(runs.length,6);
  assert.equal(runs.at(-1).language,"python");
  assert.ok(runs.at(-1).code.includes(Buffer.from(original).toString("base64")));
  assert.ok(await by("labPrev").isDisabled());
  await by("labNext").click();
  assert.ok(await by("labNext").isDisabled());
  assert.match(await by("labValues").innerText(),/n=1, s="<b>literal<\/b>"/);
  assert.equal(await page.locator("#labValues b").count(),0);
  assert.ok(!/IF_PYTRACE/.test(await by("labResult").innerText()));
  await shot("trace");
  await by("labLine").click();
  assert.equal(await selected(),"print(n + 1)  ");
  await by("labPrev").click();
  assert.match(await by("labCounter").innerText(),/1 \/ 2/);
  await by("labUse").click();
  const afterTrace = await send("只附我的原始代码");
  assert.equal(afterTrace.practice_snapshot,original);
  assert.ok(!/IF_PYTRACE|literal|labStdin|stdout|stdin|expected/.test(JSON.stringify(afterTrace)));
  await by("openCodeLab").click();
  await source.fill("print(0)");
  assert.ok(await by("labTimeline").isHidden());
  assert.equal(await by("labValues").textContent(),"");
  await source.fill(original);
  await by("labClose").click();
  for (bad of ["blank","foreign"]) {
    await by("openCodeLab").click();
    await by("labUse").click();
    const request = await send("再看一遍");
    assert.equal(request.practice_snapshot,original);
    assert.equal(await mark.count(),0);
  }
  assert.ok(!("practice_snapshot" in await send("讲解边界")));
  assert.ok(await noStorage());
  for (const reason of ["clear","page","cache"]) {
    await by("openCodeLab").click();
    await source.fill(original);
    await by("labUse").click();
    interrupted = true;
    const first = await send("断线前的问题");
    interrupted = false;
    assert.match(await by("error").innerText(), /重新输入原消息/);
    if (reason === "clear") {
      await by("openCodeLab").click();
      await by("labClear").click();
      await by("labClose").click();
    } else if (reason === "page") await topic(206);
    else await page.evaluate(() => {
      window.dispatchEvent(new PageTransitionEvent("pagehide",{persisted:true}));
      window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true}));
    });
    assert.equal(await source.inputValue(),"");
    const count = streams.length;
    assert.ok(await by("retryTurn").isHidden());
    await by("messageInput").fill("断线前的问题");
    await by("send").click();
    await page.locator("#send:enabled").waitFor();
    assert.equal(streams.length,count);
    assert.match(await by("error").innerText(),/重新附上/);
    await by("openCodeLab").click();
    await source.fill(original);
    await by("labUse").click();
    const resumed = await send("断线前的问题");
    assert.equal(first.client_request_id,resumed.client_request_id);
    assert.equal(resumed.practice_snapshot,original);
  }
  await page.reload();
  await by("messageInput").fill("检查这段代码");
  await by("openCodeLab").click();
  assert.equal(await source.inputValue(),"");
  await source.fill(original);
  await topic(704);
  assert.equal(await source.inputValue(),"");
  assert.ok(await lab.isHidden());
  await by("openCodeLab").click();
  await source.fill(original);
  await by("labClose").click();
  await by("memoryButton").click();
  await by("learningRevoke").click();
  await page.getByText("合成普通回复",{exact:true}).waitFor();
  assert.equal(await source.inputValue(),"");
  assert.equal(await mark.count(),0);
  assert.ok(await noStorage());
  assert.equal(runs.length,6);
  assert.deepEqual(writes,[["DELETE","api/chat/learning-access"]]);
  assert.deepEqual(errors,[]);
  console.log(width,"seven levels, history, single attachment, annotation, diff, explicit runs and revocation passed");
};
