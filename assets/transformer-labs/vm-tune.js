(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;
  const bar = (s,v,m,k=1) => `<div>${s}<div class="vm-track"><div class="vm-k${k}" style="width:${100*Math.min(1,v/m)}%"></div></div></div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-tune">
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

  window.TransformerLabs.register('vm-tail', root => {
    mount(root,[['慢事件数',1,10,1],['额外暂停总毫秒',50,300,150]],(n,t)=>{
      const slow=2+t/n, p99=n===1?2:slow;
      return [note('10 秒内 100 次暂停，每次基础 2 毫秒。额外耗时均分给末尾若干次，按最近秩取 P99。')+
        bar('前 '+(100-n)+' 次各 2 毫秒',2,slow)+bar('后 '+n+' 次各 '+slow.toFixed(1)+' 毫秒',slow,slow,3)+
        note('排序末十次，第 99 位用星号标记')+grid(5,list(10,i=>box((i===8?'★':'')+(i+91),i>=10-n?3:1))),
        `暂停 P99 为 ${p99.toFixed(1)} 毫秒，最大 ${slow.toFixed(1)} 毫秒。非暂停时间占 ${(100-(200+t)/100).toFixed(1)}%，不等同于请求吞吐率。`];
    });
  });

  window.TransformerLabs.register('vm-eden', root => {
    mount(root,[['每块幸存区 MiB',4,48,12],['分配速率 MiB/秒',40,300,160],['每轮需留存 MiB',8,40,24]],(s,r,v)=>{
      const e=160-2*s, rate=r/e, spill=Math.max(0,v-s);
      return [note('经典分代模型，年轻代 160 MiB。假定每轮相同留存量，上一批下轮死亡，无达龄晋升，忽略停顿时长。')+
        `<div class="vm-part">${[e,s,s].map((x,i)=>`<div class="vm-k${i}" style="flex:${x}"></div>`).join('')}</div>`+
        row(box('Eden '+e),box('甲 '+s,1),box('乙 '+s,2))+
        bar('每轮溢出 '+spill+' MiB',spill,40,3),
        `约每 ${(1000/rate).toFixed(0)} 毫秒回收一次，溢出晋升 ${(rate*spill).toFixed(1)} MiB/秒。单区达到 ${v} MiB 后继续扩大只会缩短间隔。`];
    });
  });

  window.TransformerLabs.register('vm-headroom', root => {
    mount(root,[['启动时已用百分比',40,95,75],['净分配 MiB/秒',50,300,150],['首次释放需时（百毫秒）',2,30,20]],(pct,r,t)=>{
      const start=10*pct, end=start+r*t/10, gap=1000-end;
      return [note('堆 1000 MiB，净增长恒定，首次释放之前没有其他空间回流。用整堆占用做时间预算，不对应特定收集器参数。')+
        list(5,i=>{const v=start+r*t*i/40;return bar(`${(t*i/40).toFixed(3)} 秒 · 需求 ${v} MiB`,v,1000,v>=1000?3:1)}).join(''),
        `剩余空间可撑 ${((1000-start)/r).toFixed(2)} 秒。`+(gap>0?`首次释放前余 ${gap} MiB。`:gap===0?'刚好耗尽，没有安全余量。':`缺 ${-gap} MiB，可能出现分配停滞。`)];
    });
  });
})();
