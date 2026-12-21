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
  const plot = (a,max) => `<div class="infra-plot">${a.map(x=>`<i title="${fmt(x)}" style="height:${100*x/max}%"></i>`).join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-train">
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

  window.TransformerLabs.register('infra-scale', root => {
    mount(root, [["缩放指数",0,24,8],["梯度格式",["FP16","BF16"]]], (s,b)=>{
      const lo=b?-126:-14,hi=b?127:15,exps=[-30,-22,-16,-8,0,3]
      const states=exps.map(e=>e+s<lo?0:e+s>hi?3:2)
      return [note(`模拟整批梯度乘 2 的 ${s} 次方后转换，次正规数清零。仅取二的整数次幂，正常指数 ${lo} 至 ${hi}。`)+grid(3,['原指数','缩放后','状态'].map(x=>cell(x,1)).concat(exps.flatMap((e,i)=>[cell(e),cell(e+s),cell(['归零','','保留','溢出'][states[i]],states[i])]))),
        `${states.filter(x=>!x).length} 项归零，${states.filter(x=>x===3).length} 项溢出。${states.includes(3)?'跳过更新并降低缩放。':'在高精度中除回缩放倍数，已归零的值无法恢复。'}这里只比较范围。`]
    });
  });

  window.TransformerLabs.register('infra-fusion', root => {
    mount(root, [["张量大小（MB）",1,100,10],["单次启动微秒",1,15,5]], (n,l)=>{
      const t=6*n+3*l,f=2*n+l
      return [note('三次一元操作串行，每次读写整张量。带宽 1 TB/s，十进制单位，忽略计算与缓存。条带依次为启动、访存。')+track(`分开 · ${3*l} + ${6*n} 微秒`,[3*l,6*n],t)+note('融合后，深色中间张量无需写回显存。')+grid(4,['输入','中间一','中间二','输出'].map((v,i)=>cell(v,i===1||i===2?3:0)))+track(`融合 · ${l} + ${2*n} 微秒`,[l,2*n],t),
        `中间值留在寄存器，减少 ${4*n} MB 流量与 ${2*l} 微秒启动。融合后 ${f} 微秒，${2*n>l?'搬运占主导':2*n===l?'两项相等':'启动占主导'}。`]
    });
  });

  window.TransformerLabs.register('infra-loader', root => {
    mount(root, [["预取槽位",1,5,2],["第六批读取毫秒",2,30,15]], (q,slow)=>{
      const starts=[],idle=[]
      let ready=0,end=0
      for(let i=0;i<10;i++){
        ready=Math.max(ready,starts[i-q]??0)+(i===5?slow:2)
        starts.push(Math.max(ready,end))
        idle.push(starts[i]-end)
        end=starts[i]+5
      }
      return [note('单生产者开始读时占槽，计算开始时释放。每批计算 5 毫秒。各列为该批开算前的空等毫秒，纵轴上限 30。')+plot(idle,30)+grid(5,idle.map((x,i)=>cell(`${i+1}批 ${x}`,x?3:0))),
        `共空等 ${sum(idle)} 毫秒，十批耗时 ${end} 毫秒。第六批等待 ${idle[5]} 毫秒，首批冷启动仍需 2 毫秒。`]
    });
  });

  window.TransformerLabs.register('infra-memory', root => {
    mount(root, [["十亿参数",1,8,4],["微批样本",1,16,8],["激活",["全存","重算保留四分之一"]]], (p,b,c)=>{
      const a=[2*p,2*p,12*p,2*b/(c?4:1),4],t=sum(a)
      return [note('十进制 GB。混合精度 Adam，每参数含 4 字节主权重与两个 4 字节矩。固定长度下假设激活每样本 2 GB，另留 4 GB。')+bars(['权重','梯度','主权重与矩','激活','临时区'],a,'GB',Math.max(80,...a))+track('合计与 80 GB 容量（超出时截断）',[Math.min(t,80)],80),
        `预计 ${t} GB，${t>80?'超出':'剩余'} ${Math.abs(t-80)} GB。${16*p+4>=80?'仅压缩激活已无法容纳，考虑分片。':'重算会增加前向工作量，实际还需测碎片。'}`]
    });
  });

  window.TransformerLabs.register('infra-barrier', root => {
    mount(root, [["末进程读取毫秒",1,20,10],["末进程计算毫秒",4,16,8]], (r,c)=>{
      const rows=[[2,9],[4,8],[3,7],[r,c]],end=Math.max(...rows.map(sum))
      return [note('同刻启动，条带依次为读取、计算和到达屏障后的等待。忽略屏障本身耗时。')+rows.map((a,i)=>track(`进程 ${i} · ${a.join(' + ')} + ${end-sum(a)} 毫秒`,[...a,end-sum(a)],end)).join(''),
        `第 ${end} 毫秒放行。四个进程合计等待 ${4*end-sum(rows.flat())} 进程毫秒，最慢进程编号 ${rows.flatMap((a,i)=>sum(a)===end?[i]:[]).join('、')}。`]
    });
  });

  window.TransformerLabs.register('infra-ddp', root => {
    mount(root, [["卡数",1,8,4],["批量",["总量固定","单卡固定"]],["暴露同步毫秒",0,30,10]], (n,weak,s)=>{
      const b=weak?840:840/n,t=b/10+(n>1?s:0)
      return [note('单卡每毫秒处理 10 个样本，等分且同步平均梯度。多卡每步另付固定未重叠同步时间。')+grid(Math.min(n,4),seq(n,i=>cell(`${i}卡 ${b}样本`,1)))+track(`计算 ${fmt(b/10)} + 同步 ${n>1?s:0} 毫秒`,[b/10,n>1?s:0],114),
        `全局批量 ${b*n}，吞吐 ${fmt(b*n*1000/t)} 样本/秒，较单卡 ${fmt(b*n/t/10)} 倍，扩展效率 ${pct(b/t/10)}。${weak?'全局批量改变，须复核收敛。':'每卡工作随卡数减少。'}`]
    });
  });
})();
