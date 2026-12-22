(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;
  const bar = (s,v,m,k=1) => `<div>${s}<div class="vm-track"><div class="vm-k${k}" style="width:${100*Math.min(1,v/m)}%"></div></div></div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-observe">
      <div class="tl-controls">${fields.map(([name,a,b,v]) =>
        `<label>${name} ${Array.isArray(a)
          ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="vm-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.vm-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('vm-log', root => {
    const logs=['GC(4) Pause Young (Normal) (G1 Evacuation Pause) 420M->160M(512M) 9.500ms','GC(7) Pause Young (Mixed) (G1 Evacuation Pause) 460M->230M(512M) 24.000ms','GC(9) Pause Full (G1 Compaction Pause) 508M->436M(512M) 138.000ms'];
    mount(root,[['日志样本',['年轻代','混合','全堆']],['目标毫秒',5,150,20]],(i,t)=>{
      const [,a,b,m,ms]=logs[i].match(/(\d+)M->(\d+)M\((\d+)M\) ([\d.]+)ms/).map(Number);
      return [note('独立模拟日志，括号内为本次堆容量，单位 MiB。')+row(box(logs[i]))+
        bar('回收前 '+a,a,m)+bar('回收后 '+b,b,m,2)+bar('停顿 '+ms+' 毫秒',ms,150,ms>t?3:2),
        `净减少 ${a-b} MiB，占原用量 ${((a-b)*100/a).toFixed(1)}%。停顿${ms>t?'超出 '+(ms-t)+' 毫秒':'达标'}。仅此行不能确定晋升量。`];
    });
  });

  window.TransformerLabs.register('vm-sample', root => {
    const counts=[100,102,104,105,108,110], times=[1200,1220,1240,1360,1390,1410];
    mount(root,[['起点秒',0,2,1],['窗口秒',1,3,2]],(a,w)=>{
      const b=a+w,n=counts[b]-counts[a],dt=times[b]-times[a];
      return [note('同一进程的 jstat 样本。上行为秒，下方为累计 YGC 次数和 YGCT 秒数。')+
        grid(3,counts.map((v,i)=>box(`${i} 秒<br>${v} 次<br>${(times[i]/1000).toFixed(2)} 秒`,i===a||i===b?2:i>a&&i<b?1:0)))+
        bar('窗口耗时 '+dt+' 毫秒',dt,210),
        `新增 ${n} 次，平均每次 ${(dt/n).toFixed(1)} 毫秒，年轻代回收耗时占窗口 ${(dt/w/10).toFixed(2)}%。`];
    });
  });

  window.TransformerLabs.register('vm-budget', root => {
    mount(root,[['堆上限（256 MiB 份数）',2,8,5],['线程数',50,600,200],['每栈 KiB',['1024','512','2048']]],(h,n,p)=>{
      const parts=[256*h,n*[1,.5,2][p],256,192], total=parts.reduce((a,b)=>a+b);
      return [note('容器 2048 MiB。假设栈全部驻留，另估直接内存及其他本地开销。各项为预算，实际驻留需实测。')+
        grid(2,parts.map((v,i)=>box(['堆','线程栈','直接内存','其他'][i]+'<br>'+v+' MiB',i%2+1)))+
        bar('合计 '+total+' / 2048 MiB',total,2048,total>2048?3:2),
        total>2048?`超预算 ${total-2048} MiB，有容器终止风险，未必出现 Java OOM。`:`预计余量 ${2048-total} MiB，仍需核对进程峰值。`];
    });
  });

  window.TransformerLabs.register('vm-retained', root => {
    mount(root,[['工作线程',['持有负载','已经退出']],['缓存条目数',1,8,4],['静态缓存',['连接','断开']]],(w,n,c)=>{
      const payload=n*12, retained=1+n+(w?payload:0);
      return [note('简化堆转储，单位 MiB。缓存自身 1，每个索引 1，每份负载 12。工作线程若存活则直接持有全部负载。')+
        grid(2,[box(c?'静态根 ×':'静态根 ↓',c?0:1),box(w?'线程 ×':'线程 ↓',w?0:1),box('缓存 1<br>↓ 索引 '+n,c?3:2),box(w?'无旁路':'直达 ↓',w?0:1)])+
        row(box('↘ 共享负载 '+payload,c&&w?3:2)),
        `断开前缓存保留大小 ${retained} MiB。本图当前可回收 ${c?retained:0} MiB，仍可达 ${1+n+payload-(c?retained:0)} MiB。`];
    });
  });

  window.TransformerLabs.register('vm-oom', root => {
    mount(root,[['每批保留',['直接缓冲区','新类加载器及类','普通对象','及时释放']],['批次',1,12,6],['堆上限 MiB',128,512,256]],(p,n,h)=>{
      const caps=[h,96,64], base=[80,16,24], step=[[1,16,0],[2,0,5],[24,0,0],[0,0,0]][p];
      const stop=Math.min(...step.map((v,i)=>v?Math.floor((caps[i]-base[i])/v)+1:Infinity));
      const vals=step.map((x,i)=>base[i]+Math.min(n,stop)*x), fail=vals.findIndex((v,i)=>v>caps[i]);
      return [note('每批后已回收临时量。假定各池独立且硬限固定，条形封顶，数字显示需求。忽略分配瞬时峰值。')+
        vals.map((v,i)=>bar(`${['堆','直接内存','元空间'][i]}　${v} / ${caps[i]} MiB`,v,caps[i],v>caps[i]?3:1)).join(''),
        fail<0?'尚未超限。'+(p===3?'保留量不增长。':`照此增长第 ${stop} 批会超限。`):
        `第 ${stop} 批停止。${['Java heap space，查堆转储的保留路径','直接缓冲区不足，查缓冲池用量和释放','Metaspace，查加载器数量和类卸载'][fail]}。`];
    });
  });

  window.TransformerLabs.register('vm-valley', root => {
    mount(root,[['负载模型',['无界保留','有界预热','临时峰值']],['观察轮数',2,8,5]],(p,n)=>{
      const lows=list(n,i=>80+20*[i,Math.min(i,3),0][p]), peaks=lows.map((v,i)=>v+(i<4?180:60));
      return [note('每轮全堆回收，单位 MiB。第五轮起临时分配下降。柱顶为回收前，实色段为回收后。')+
        `<div class="vm-valley">${lows.map((v,i)=>`<div style="height:${peaks[i]/4}%"><div style="height:${100*v/peaks[i]}%">${v}</div></div>`).join('')}</div>`+
        note('峰值序列 '+peaks.join(' → ')),
        `谷底净增 ${lows.at(-1)-80} MiB，最后一轮比上轮增加 ${lows.at(-1)-lows.at(-2)} MiB。需结合业务规模、缓存上限与根路径验证。`];
    });
  });
})();
