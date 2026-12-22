(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;
  const bar = (s,v,m,k=1) => `<div>${s}<div class="vm-track"><div class="vm-k${k}" style="width:${100*Math.min(1,v/m)}%"></div></div></div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-age">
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

  window.TransformerLabs.register('vm-tenure', root => {
    mount(root,[['一岁 MiB',1,10,5],['目标 MiB',4,16,9],['阈值上限',1,8,6]],(x,target,max)=>{
      const sizes=[x,4,3,2], sums=sizes.map((_,i)=>sizes.slice(0,i+1).reduce((a,b)=>a+b));
      const hit=sums.findIndex(v=>v>target), limit=Math.min(max,hit<0?16:hit+1);
      return [note('模拟年龄表计算，容量 20 MiB。比较累计字节数，首次严格超过目标的年龄再受上限约束。')+
        sums.map((v,i)=>bar(`${i+1} 岁增加 ${sizes[i]}，累计 ${v} MiB${i===hit?' · 首次超出':''}`,v,20,i===hit?2:1)).join(''),
        `下轮阈值 ${limit} 岁。若全部继续存活，按复制前年龄 ≥ 阈值估算，${sizes.slice(limit-1).reduce((a,b)=>a+b,0)} MiB 达龄，未计空间不足。`];
    });
  });

  window.TransformerLabs.register('vm-survivors', root => {
    mount(root,[['回收轮次',1,6,3],['每区格数',2,9,5],['年龄阈值',1,4,3]],(n,cap,limit)=>{
      let from=[],to=[],old=0,overflow=0;
      for(let i=1;i<=n;i++){
        from=to;to=[];
        for(const age of [...from,0,0]){
          if(age>=limit) old++;
          else if(to.length===cap) overflow++;
          else to.push(age+1);
        }
      }
      const lane=(name,xs,k)=>name+grid(3,list(cap,i=>box(xs[i]||'·',xs[i]?k:0)));
      return [note('每轮 Eden 新增两格，全部存活。旧幸存者优先，复制前检查年龄，成功复制才加一。数字为年龄。')+
        lane('回收前 S'+((n-1)%2),from,1)+row(box('＋ Eden 两格'),'↓',box('原区清空'))+
        lane('回收后 S'+n%2,to,2),
        `累计 ${2*n} 格，幸存区 ${to.length}，达龄晋升 ${old}，空间不足晋升 ${overflow}。`];
    });
  });

  window.TransformerLabs.register('vm-reserve', root => {
    mount(root,[['存活 MiB',0,80,32],['其中达龄比例（十分之几）',0,10,3],['老年代空闲 MiB',0,90,24]],(live,p,free)=>{
      const aged=Math.floor(live*p/10), spill=Math.max(0,live-aged-12), need=aged+spill;
      return [note('年轻代已用 80 MiB，目标幸存区 12 MiB。按整 MiB 向下取达龄量，假定老年代连续可用，忽略具体收集器触发策略。')+
        bar('最坏全部晋升 80',80,90,3)+bar('本轮达龄 '+aged+' ＋ 溢出 '+spill,need,90)+bar('可接收 '+free,free,90,2),
        (free>=80?'可覆盖最坏情况。':'无法担保所有对象晋升。')+(free>=need?`本轮仍可完成，余 ${free-need} MiB。`:`本轮缺 ${need-free} MiB，需额外回收或扩容。`)];
    });
  });

  window.TransformerLabs.register('vm-large', root => {
    mount(root,[['对象 MiB（含头）',3,24,17],['每区 MiB',['4','2']],['区 3',['占用','释放']]],(v,p,f)=>{
      const size=p?2:4, need=Math.ceil(v/size), heap=f?'X.....X..X..':'X..X..X..X..', start=heap.indexOf('.'.repeat(need));
      return [note('G1 示意，所选对象均超过半区。按编号首次适配，跨行仍连续，忽略扩堆和回收重试。')+
        grid(4,[...heap].map((x,i)=>box(i+' '+(x==='X'?'旧':start>=0&&i>=start&&i<start+need?'新':'空'),x==='X'?3:start>=0&&i>=start&&i<start+need?2:0))),
        `原有 ${heap.split('.').length-1} 个空区，需要连续 ${need} 区。`+(start<0?'当前找不到连续区间。':`末区剩 ${need*size-v} MiB 不能供普通分配。`)];
    });
  });
})();
