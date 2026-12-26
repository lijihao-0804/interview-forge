// Route all API requests through an isolated IF TestClient. Only AgentHub is simulated.
const assert = require("node:assert/strict");
const path = require("node:path");
const {spawn} = require("node:child_process");
const {createInterface} = require("node:readline");

async function checkAttribution(page, request, width, shots) {
  const topic = page.locator(".profile-topic");
  const overview = page.locator("#profileOverview");
  const snapshots = [];
  for (const [step,total,passed] of [["base",7,4],["repeat",15,12],["other",17,14]]) {
    assert.equal((await request("/fixture/attribution","POST",{step})).status,200);
    await page.locator("#profileRefresh").click();
    await page.locator("#profileTopic").selectOption("栈");
    await topic.scrollIntoViewIfNeeded();
    assert.ok(await topic.isVisible());
    assert.ok(await topic.evaluate(n => n.scrollWidth <= n.clientWidth+1));
    if (shots) await page.screenshot({path:path.join(shots,"attribution-"+step+"-"+width+".png")});
    snapshots.push({total,passed,topic:await topic.innerText(),overview:await overview.innerText()});
  }
  for (const row of snapshots) {
    assert.ok(row.topic.includes("本期全部提交 "+row.total+" 次，通过 "+row.passed+" 次"),row.topic);
    assert.match(row.topic,/自报独立 3 题，自报有辅助 1 题/);
    // The other topics from the original fixture contribute six submissions, four passed.
    assert.match(row.overview,new RegExp("本期全部提交\\s*"+(row.total+6)+" 次"));
    assert.match(row.overview,new RegExp("其中通过\\s*"+(row.passed+4)+" 次"));
    assert.match(row.overview,/自报独立\s*3 题/);
    assert.match(row.overview,/自报有辅助\s*1 题/);
    for (const text of [row.topic,row.overview]) {
      assert.match(text,/暂无独立复测证据/);
      assert.doesNotMatch(text,/表现较稳定|建议再做独立练习|独立通过率|80%/);
    }
  }
}

module.exports = async function verify(ctx,origin,width,shots,errors,root,python) {
  const server = spawn(python || "python", ["-B","-X","utf8","-m","tests.coach_profile_browser"], {
    cwd:root, windowsHide:true, stdio:["pipe","pipe","inherit"]
  });
  const queue = [], streams = [];
  const done = new Promise(resolve => server.once("exit", code => {
    while (queue.length) queue.shift().reject(new Error("fixture stopped"));
    resolve(code);
  }));
  createInterface({input:server.stdout}).on("line",line => queue.shift().resolve(JSON.parse(line)));
  const request = (path, method="GET", body=null) => new Promise((resolve,reject) => {
    queue.push({resolve,reject});
    server.stdin.write(JSON.stringify({path,method,body})+"\n");
  });
  const counts = async () => JSON.parse((await request("/fixture/counts")).text);
  async function tab() {
    const page = await ctx.newPage();
    page.on("pageerror", e => errors.push(e.message));
    page.setDefaultTimeout(6500);
    for (const script of ["coach-math.js","coach-basis.js"]) {
      await page.route(origin+"/assets/"+script+"*", route =>
        route.fulfill({path:path.join(root,"assets",script),contentType:"application/javascript"}));
    }
    await page.route(origin+"/api/**", async route => {
      const req = route.request(), u = new URL(req.url()), data = req.postDataJSON();
      if (u.pathname.endsWith("/stream")) streams.push(data);
      const reply = await request(u.pathname+u.search,req.method(),data);
      if (reply.status >= 400 && !(remoteRevoke && u.pathname === "/api/chat/learning-profile" &&
        [403,404,409].includes(reply.status))) errors.push(req.method()+" "+u.pathname+" "+reply.status);
      return route.fulfill({status:reply.status,body:reply.text,
        contentType:u.pathname.endsWith("/stream") ? "text/event-stream" : "application/json"});
    });
    await page.goto(origin+"/pages/ai-assistant.html");
    await page.locator("#send:enabled").waitFor();
    return page;
  }
  let remoteRevoke=false;
  try {
    // Start the UI timeout only once the isolated database and TestClient are ready.
    assert.deepEqual(await counts(),[[0,0,0],0]);
    const page = await tab();
    const by = id => page.locator("#"+id);
    const shot = async name => {
      assert.ok(await page.evaluate(() => [...document.querySelectorAll(
        "#profileDialog,.profile-scroll,#profileContent,#profileNotes,.profile-path,#noteForm,#profileFilter"
      )].every(n => n.scrollWidth <= n.clientWidth+1)),"overflow "+name);
      if (shots) await page.screenshot({path:path.join(shots,name+"-"+width+".png")});
    };
    await by("memoryButton").click();
    await by("learningGrant").click();
    await by("profileOpen").click();
    await by("profileContent").waitFor();
    assert.match(await by("profileOverview").innerText(),/6 次/);
    assert.match(await by("profilePlan").innerText(),/#206/);
    await by("profileDays").selectOption("1");
    await by("profileContent").waitFor();
    assert.match(await by("profileOverview").innerText(),/4 次/);
    await by("profileDays").selectOption("30");
    await by("profileContent").waitFor();
    assert.match(await by("profileOverview").innerText(),/9 次/);
    await by("profileDays").selectOption("7");
    await by("profileMinutes").fill("30");
    await by("profileRefresh").click();
    await by("profileContent").waitFor();
    await shot("plan");
    assert.equal(await by("profileTopic").inputValue(),"链表");
    await page.locator(".profile-path button").filter({hasText:"二叉树"}).click();
    assert.equal(await by("profileTopic").inputValue(),"二叉树");
    await by("profileGraph").scrollIntoViewIfNeeded();
    assert.match(await page.locator(".profile-topic").innerText(),/本期暂无提交/);
    assert.match(await page.locator(".profile-topic").innerText(),/暂无独立复测证据/);
    assert.doesNotMatch(await by("profileGraph").innerText(),/80%|较稳定/);
    await shot("graph");
    await by("noteEvidence").selectOption({index:1});
    assert.match(await by("noteEvidence").inputValue(),/^146\//);
    await by("noteCompletion").selectOption("assisted");
    await by("noteError").selectOption("boundary");
    await by("noteSave").click();
    await page.locator(".profile-record").waitFor();
    await by("profileNotes").scrollIntoViewIfNeeded();
    await shot("memory");
    assert.match(await by("profileErrors").innerText(),/边界条件/);
    assert.match(await page.locator(".profile-topic").innerText(),/自报独立 0 题，自报有辅助 1 题/);
    assert.deepEqual(await counts(),[[0,0,0],0]);
    await page.evaluate(()=>window.dispatchEvent(new MessageEvent("message",{source:window.parent,origin:location.origin,data:{
      type:"interviewforge:page-context",context:{path:"/book",title:"hidden",selected_text:"must not send"}}})));
    await by("profileAsk").click();
    const question = "请解读我的近7天学习画像，可用30分钟";
    assert.equal(await by("messageInput").inputValue(),question);
    assert.equal(streams.length,0);
    await by("send").click();
    await page.getByText("考虑访问顺序。",{exact:true}).waitFor();
    await page.locator("#send:enabled").waitFor();
    assert.deepEqual(Object.keys(streams[0]).sort(),["client_request_id","message"]);
    assert.deepEqual(await counts(),[[2,1,1],1]);
    const second = await tab();
    await second.locator("#memoryButton").click();
    await second.locator("#profileOpen").click();
    await second.locator(".profile-record").waitFor();
    await by("memoryButton").click();
    await by("profileOpen").click();
    await page.locator(".profile-record").getByText("纠正",{exact:true}).click();
    await by("noteCompletion").selectOption("independent");
    await by("noteSave").click();
    await by("profileDialog").waitFor({state:"hidden"});
    await second.locator("#profileDialog").waitFor({state:"hidden"});
    await page.getByText("考虑访问顺序。",{exact:true}).waitFor({state:"detached"});
    // A correction clears both dialogs before the replacement session is selected.
    // Selecting that session resets the profile entry once more.
    await page.locator("#send:enabled").waitFor();
    await by("memoryButton").click();
    await by("profileOpen").click();
    await page.locator(".profile-record").waitFor();
    assert.match(await by("profileRecords").innerText(),/独立完成/);
    assert.match(await page.locator(".profile-topic").innerText(),/自报独立 1 题，自报有辅助 0 题/);
    page.once("dialog",popup => popup.accept());
    await page.locator(".profile-record").getByText("删除",{exact:true}).click();
    await by("profileDialog").waitFor({state:"hidden"});
    await page.locator("#send:enabled").waitFor();
    await second.locator("#send:enabled").waitFor();
    await second.locator("#memoryButton").click();
    await second.locator("#profileOpen").waitFor();
    await by("memoryButton").click();
    await by("learningRevoke").click();
    await second.locator("#learningGrant").waitFor();
    assert.doesNotMatch(await second.locator("#learningState").innerText(), /已授权/);
    await second.locator("#learningGrant").click();
    await second.locator("#profileOpen").click();
    await second.locator("#profileContent").waitFor();
    assert.match(await second.locator(".profile-topic").innerText(),/自报独立 0 题，自报有辅助 0 题/);
    const before = await counts();
    await checkAttribution(second,request,width,shots);
    assert.deepEqual(await counts(),before);
    remoteRevoke=true;
    assert.equal((await request("/api/chat/learning-access","DELETE",{})).status,200);
    await second.evaluate(()=>window.dispatchEvent(new Event("focus")));
    await second.locator("#profileDialog").waitFor({state:"hidden"});
    assert.equal(await second.locator("#profileOverview").textContent(),"");
    assert.equal(await second.locator("#profileGraph").textContent(),"");
    assert.doesNotMatch(await second.locator("#learningState").textContent(), /已授权/);
    assert.equal(await second.locator("#profileContent").textContent().then(t=>t.includes("独立完成 3 道")),false);
    // The last session/account read outlives the dialog on a remote opt-out.
    // Keep both routes alive until it settles, then prevent new focus reads.
    await Promise.all([page,second].map(tab=>tab.unrouteAll({behavior:"wait"})));
    assert.equal(streams.length,1);
    assert.deepEqual(errors,[]);
    console.log(width,"real IF TestClient: opt-in, periods, plan, graph, memory, signed query, cross-tab correction, attribution and revocation passed");
  } finally {
    await ctx.close();
    server.stdin.end();
    assert.equal(await done,0);
  }
};
