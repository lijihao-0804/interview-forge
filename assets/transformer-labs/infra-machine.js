(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((x,y) => x+y,0);
  const fmt = x => +x.toFixed(2);
  const pct = x => fmt(100*x)+'%';
  const note = s => '<div class="tl-note">'+s+'</div>';
  const cell = (s,k=0) => `<span class="infra-c${k}">${s}</span>`;
  const grid = (n,a) => `<div class="infra-grid" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${a.join('')}</div>`;
  const track = (label,parts,max) => `<div>${label}<div class="infra-track">${parts.map((x,i)=>`<i class="infra-c${i%3+1}" style="width:${100*x/max}%"></i>`).join('')}</div></div>`;
  const bars = (names,a,unit,max=Math.max(...a)) => a.map((x,i)=>track(names[i]+' · '+fmt(x)+' '+unit,[x],max||1)).join('');

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-machine">
      <div class="tl-controls">${fields.map(([title,a,b,v])=>`<label>${title} ${Array.isArray(a)
        ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
        : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}</div>
      <div class="infra-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...controls.map(el=>{
        if (el.type==='range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.infra-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el=>el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('infra-step', root => {
    mount(root, [["计算加速倍数",1,8,2],["读取毫秒",1,30,12]], (x,r)=>{
      const t=r+40/x+8
      return [note('串行执行，条带依次为读取、计算和同步，单位为毫秒。')+track('基线 12 + 40 + 8',[12,40,8],78)+track(`调整后 ${r} + ${fmt(40/x)} + 8`,[r,40/x,8],78),
        `每步 ${fmt(t)} 毫秒，整体加速 ${fmt(60/t)} 倍。即使计算耗时降到零，仍需 ${r+8} 毫秒。`]
    });
  });

  window.TransformerLabs.register('infra-supply', root => {
    mount(root, [["每秒解码样本",20,180,60],["每秒训练样本",20,180,80]], (d,g)=>{
      const ready=Math.min(120,d),done=Math.min(ready,g)
      return [note('存储每秒送入 120 个样本。连续流近似，缓冲无限，各级可并行。')+grid(3,['读取','解码','训练'].map((s,i)=>cell(s+' '+[120,ready,done][i],i+1)))+bars(['原始队列增长','待训练队列增长'],[120-ready,ready-done],'个/秒',120),
        `持续输出 ${done} 个/秒，训练能力使用 ${pct(done/g)}。优先检查${['存储','解码','训练'].filter((_,i)=>[120,d,g][i]===done).join('和')}。`]
    });
  });

  window.TransformerLabs.register('infra-cache', root => {
    mount(root, [["缓存页数",1,6,5],["第二轮",["顺序","逆序"]]], (cap,rev)=>{
      const pages=[], cost=[]
      const history=seq(12,i=>{
        const p=i>=6&&rev?12-i:i%6+1,j=pages.indexOf(p)
        if(j>=0) pages.splice(j,1)
        pages.push(p)
        if(pages.length>cap) pages.shift()
        cost.push(j<0?10:1)
        return cell(p+(j<0?'读':'中'),j<0?0:2)
      })
      const t=sum(cost.slice(6))
      return [note('每行一轮。读＝缺页读盘 10 毫秒，中＝命中 1 毫秒。初始空，淘汰最久未用页，无预读。')+grid(6,history)+note('末态从旧到新')+grid(cap,pages.map(p=>cell(p,1))),
        `第二轮命中 ${cost.filter(x=>x===1).length}/6，用时 ${t} 毫秒。磁盘未变，表观吞吐为首轮的 ${fmt(60/t)} 倍。`]
    });
  });

  window.TransformerLabs.register('infra-roof', root => {
    mount(root, [["示例设备",["CPU","GPU"]],["每字节浮点运算",1,256,64]], (gpu,x)=>{
      const peak=gpu?200:4,bw=gpu?1:0.1,k=peak/bw,y=Math.min(x/k,1)
      return [note(`线性坐标，横轴 0–256 次/字节，纵轴 0–${peak} TFLOP/s。带宽 ${bw} TB/s。虚线标拐点。`)+`<svg viewBox="0 0 276 126" width="100%" role="img" aria-label="屋顶线与当前上限"><path d="M10 10V112H266 M${10+k} 12V112" fill="none" stroke="currentColor" stroke-dasharray="3 3"/><path d="M10 112L${10+k} 12H266" fill="none" stroke="var(--brand)" stroke-width="3"/><circle cx="${10+x}" cy="${112-y*100}" r="5" fill="currentColor"/></svg>`,
        `拐点 ${k} 次/字节。上限为峰值与带宽乘强度中的较小值，即 ${fmt(y*peak)} TFLOP/s，${x===k?'两者平衡':x<k?'受带宽限制':'受算力限制'}。忽略启动和缓存效应。`]
    });
  });

  window.TransformerLabs.register('infra-warp', root => {
    mount(root, [["步长（字）",1,8,1],["起点偏移（字）",0,7,0]], (s,o)=>{
      const words=seq(32,i=>o+i*s), sectors=[...new Set(words.map(x=>x>>3))]
      return [note('32 线程各读一个 4 字节字。从扇区边界加上起点偏移。每行一个被访问的 32 字节扇区，格内为线程号。忽略缓存。')+grid(8,sectors.flatMap(b=>seq(8,i=>{
        const t=words.indexOf(b*8+i)
        return t<0?cell('·'):cell(t,1)
      }))),`读 ${sectors.length} 个扇区，共 ${32*sectors.length} 字节。有效数据 128 字节，占 ${pct(4/sectors.length)}。`]
    });
  });

  window.TransformerLabs.register('infra-stream', root => {
    mount(root, [["执行方式",["双缓冲","串行"]],["复制毫秒",1,8,3]], (serial,c)=>{
      let end=0,copy=0
      const rows=seq(4,i=>{
        const start=serial?end:copy
        copy=start+c
        const run=Math.max(end,copy)
        end=run+5
        return [start,run]
      })
      const total=4*(c+5)
      return [note('四批从左到右共用时间轴。每行一批，先复制再计算 5 毫秒。复制与计算各有一个独立引擎。')+rows.map(([s,r])=>`<div class="infra-track"><i class="infra-c1" style="margin-left:${pct(s/total)};width:${pct(c/total)}"></i><i class="infra-c2" style="margin-left:${pct((r-s-c)/total)};width:${pct(5/total)}"></i></div>`).join(''),
        `总计 ${end} 毫秒，比串行节省 ${total-end} 毫秒。计算引擎忙碌 ${pct(20/end)}。`]
    });
  });
})();
