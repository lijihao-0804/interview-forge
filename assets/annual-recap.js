/* One source for the closing scene, printable sheet and local PNG. */
window.AnnualRecap = function (d, helpers) {
  "use strict";
  const {year, fmt, esc, icon, date} = helpers;
  const days = Object.keys(d.daily_calendar||{}).filter(key => {
    const day = new Date(key+"T00:00:00Z");
    return key.startsWith(year+"-") && d.daily_calendar[key]>0 &&
      !isNaN(day) && day.toISOString().slice(0,10)===key;
  }).sort();
  const activity = Array.from({length:12}, () => ({days:0,seconds:0,ac:0,total:0,reviews:0}));
  let run=0, best=0, end=0;
  days.forEach((day,i)=>{
    const m = activity[+day.slice(5,7)-1];
    m.days++;
    m.seconds+=Number(d.daily_seconds?.[day])||0;
    m.ac+=Number(d.daily_submissions?.[day]?.ac)||0;
    m.total+=Number(d.daily_submissions?.[day]?.total)||0;
    m.reviews+=Number(d.daily_reviews?.[day])||0;
    run=i && Date.parse(day)-Date.parse(days[i-1])===86400000 ? run+1 : 1;
    if (run>best) {best=run;end=i;}
  });
  const streak = days.slice(end-best+1,end+1);
  const monthly = activity.map(m=>m.days);
  const high = Math.max(...monthly);
  const peak = monthly.indexOf(high);
  const months = monthly.filter(Boolean).length;
  const active = days.length || Number(d.active_days) || 0;
  const clock = Number(d.total_seconds)||0;
  const hours = Math.floor(clock/3600), minutes = Math.floor(clock/60)%60;
  const duration = hours ? [fmt(hours),"小时"+(minutes?" "+minutes+" 分":"")] :
    minutes?[fmt(minutes),"分钟"]:clock?[fmt(clock),"秒"]:["—","暂无记录"];
  const s=d.submission_stats||{}, total=s.total||d.total_submissions||0;
  const rate=total ? (s.ac_rate ?? Math.round(100*(s.ac||0)/total)) : null;
  const top=Object.entries(d.module_distribution||{}).sort((a,b)=>b[1]-a[1])[0];
  const topic=top && (d.module_titles?.[top[0]] || top[0]);
  const details = [
    ["学习天数",fmt(active),"天"],
    ["累计记录时长",...duration],
    ["最长连续学习",fmt(best||d.longest_streak),"天"],
    ["代码提交",fmt(total),"次"],
    ["提交通过",total?fmt(s.ac):"—",total?"次 · "+rate+"%":"暂无提交"],
    ["复习次数",fmt(d.total_reviews),"次"]
  ];
  // A reader may have only bookmarks, searches or reservations. Surface those first.
  const other=[
    ["收藏内容",d.favorites,"条"],["模拟出题",d.mock_exams,"次"],["搜索次数",d.search_count,"次"],
    ["成功预约",d.gym?.total,"次"],["学习题目",d.total_problems,"道"],["书架内容",d.total_contents,"项"]
  ].filter(([,n])=>n>0).map(([k,n,u])=>[k,fmt(n),u]);
  if (!d.search_count && d.top_keywords?.length) other.push(["已收录搜索词",fmt(d.top_keywords.length),"个"]);
  const rows=details.filter((_,i)=>[active,clock,best||d.longest_streak,total,total,d.total_reviews][i]);
  if (rows.length<6) rows.push(...other.slice(0,6-rows.length));
  if (!rows.length && top) rows.push(["最常学的方向",fmt(top[1]),"次记录"]);
  const reachItems = [
    d.total_problems && fmt(d.total_problems)+" 道 Hot 100 题目",
    d.total_contents && fmt(d.total_contents)+" 项书架内容",
    d.memory_stats?.cards && fmt(d.memory_stats.cards)+" 张复习卡"
  ].filter(Boolean);
  const reach=reachItems.join("　");
  const topLine=topic?String(topic):"";
  const peaks=monthly.filter(n=>n===high).length;
  const highlight=high ? (peaks===1? (peak+1)+" 月最活跃，学习了 "+high+" 天" :
    peaks+" 个月并列最高，每月学习 "+high+" 天") : "";
  const caption=streak.length>1 ? "最长连续学习从 "+date(streak[0])+" 到 "+date(streak.at(-1)) :
    (days.length ? "第一天学习在 "+date(days[0]) : "");
  const title=year+" 年度成绩单";
  const fallbackDate=[d.latest_activity?.date,...Object.values(d.firsts||{})]
    .filter(k=>typeof k==="string" && k.startsWith(year+"-")).sort().at(-1);
  if (!rows.length && fallbackDate) rows.push(["最近一条记录",date(fallbackDate),""]);
  const labels=(d.persona||[]).slice(0,3).map(t=>t.label).join("  ·  ");
  const columns=monthly.map((n,i)=>`<div class="bar${n===high?' gold':''}" style="--i:${i};--height:${high?100*n/high:0}%">
    <i><b>${n||''}</b></i><span>${i+1}</span></div>`).join("");
  function markup() {
    return `<section class="scene end" data-id="end" data-title="年度成绩单" aria-label="年度成绩单" inert>
      <div class="sheet-wrap">
        <div class="recap">
          <header><h2>${title}</h2><span>${esc(labels)}</span></header>
          <div class="recap-body${high?"":" no-chart"}">
            <dl class="score-grid" style="--items:${Math.max(1,Math.min(rows.length,3))}">${rows.map(([key,n,unit])=>`<div><dt>${key}</dt><dd style="--digits:${Math.max(3,n.length)}"><span>${n}</span><small>${unit}</small></dd></div>`).join("")}</dl>
            ${high?`<figure class="year-chart">
              <figcaption>每月学习天数 <small>${months} 个月有记录</small></figcaption>
              <div class="columns" role="img" aria-label="${monthly.map((n,i)=>i+1+' 月 '+n+' 天').join('，')}">${columns}</div>
              <p>${highlight}</p>
            </figure>`:""}
          </div>
          <div class="takeaways">
            ${topLine?`<p><span>最常学</span><strong>${esc(topLine)}</strong></p>`:""}
            ${reach?`<p class="reach"><span>学习足迹</span>${reachItems.map(item=>`<b>${item}</b>`).join("")}</p>`:""}
            ${caption?`<p class="sheet-dates">${caption}</p>`:""}
          </div>
        </div>
        <div class="exports">
          <button class="primary" type="button" id="posterBtn">保存成绩单 ${icon("save")}</button>
          <button class="glass" type="button" id="sheetBtn">单页 PDF</button>
          <button class="text-btn" type="button" id="printBtn">打印完整报告</button>
          <button class="text-btn" type="button" data-act="replay">再看一遍 ${icon("restart")}</button>
          <a href="../library/index.html" class="to-shelf" data-navigation-policy="same-tab">学习书架 ${icon("arrow")}</a>
        </div><p role="status" id="posterStatus"></p>
      </div></section>`;
  }

  // Everything on the poster is drawn locally. No nickname, individual titles or search strings.
  async function png() {
    const image=new Image();
    image.src="../assets/annual-ridge.webp";
    await Promise.all([image.decode(),document.fonts.ready]);
    const canvas=document.createElement("canvas");
    canvas.width=1200;canvas.height=1600;
    const ctx=canvas.getContext("2d");
    const gold="#ffe0a1", ivory="#fff9ec", blue="#b8cfee", muted="#8ea9ce";
    const sans='Inter,"Microsoft YaHei",sans-serif', song='"Songti SC",SimSun,serif';
    const fill=ctx.createLinearGradient(0,0,0,925);
    fill.addColorStop(0,"#081733");fill.addColorStop(.43,"#122f62");fill.addColorStop(1,"#102956");
    ctx.fillStyle=fill;ctx.fillRect(0,0,1200,1600);
    ctx.drawImage(image,0,925,1200,675);
    const fade=ctx.createLinearGradient(0,925,0,1380);
    fade.addColorStop(0,"#102956");fade.addColorStop(1,"#10295600");
    ctx.fillStyle=fade;ctx.fillRect(0,922,1200,466);
    function line(text,x,y,size,color=ivory,face=sans,align="left",limit=1040){
      ctx.font=`${size}px ${face}`;ctx.fillStyle=color;ctx.textAlign=align;
      ctx.fillText(text,x,y,limit);
    }
    function rule(y){
      ctx.fillStyle="#adc6f050";ctx.fillRect(84,y,1032,1.6);
    }
    for(let i=0;i<250;i++){
      ctx.fillStyle=i%7?"#9bcaff6b":"#ffe2a386";
      ctx.beginPath();ctx.arc((i*347)%1200,(i*i*13+87)%1320,1+(i%5)*.24,0,Math.PI*2);ctx.fill();
    }
    line("✦   InterviewForge",84,98,34,gold);
    if (labels) line(labels,1116,98,29,blue,sans,"right",635);
    line(title,84,235,86,ivory,song);
    rule(296);
    rows.forEach(([label,n,unit],i)=>{
      const x=84+(rows.length===2?530:357)*(i%3), y=(rows.length<=3?452:375)+182*Math.floor(i/3);
      line(label,x,y,31,blue);
      const numSize=String(n).length>5?48:71;
      if (String(n).length>6) {
        line(n,x,y+71,numSize,gold,sans,"left",312);
        line(unit,x,y+111,26,ivory);
        return;
      }
      const max=unit.length>5?147:192;
      line(n,x,y+92,numSize,gold,sans,"left",max);
      const used=Math.min(ctx.measureText(n).width,max);
      line(unit,x+used+12,y+89,28,ivory,sans,"left",309-used);
    });
    rule(714);
    if (high) {
      line("每月学习天数",84,797,36);
      line(highlight,1116,797,28,gold,sans,"right",720);
      monthly.forEach((n,i)=>{
        const x=126+86*i, height=182*n/high;
        const paint=ctx.createLinearGradient(0,1075-height,0,1077);
        paint.addColorStop(0,n===high?gold:"#86c8ff");
        paint.addColorStop(1,n===high?"#d18a38":"#335b96");
        ctx.fillStyle=paint;ctx.beginPath();
        ctx.roundRect(x-21,1075-height,42,Math.max(height,2),[7,7,0,0]);ctx.fill();
        line(String(i+1)+"月",x,1124,24,blue,sans,"center");
        if(n) line(String(n),x,1055-height,28,n===high?gold:ivory,sans,"center");
      });
    }
    if (topLine) {
      const full="最常学　"+topLine;
      const chars=Array.from(full).slice(0,70);
      ctx.font="35px "+sans;

      while (chars.length && ctx.measureText(chars.join("")+"…").width>1032) chars.pop();
      line(ctx.measureText(full).width>1032 ? chars.join("")+"…" : full,84,1213,35,ivory);
    }
    if (reach) line(reach,84,1274,30,blue);
    if (caption) line(caption,84,1335,28,blue);
    if (!high) line("每一次尝试，都是新的开始。",600,972,48,gold,song,"center");
    return new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
  }
  return {days,active,monthly,activity,streak,peak,months,markup,png};
};
