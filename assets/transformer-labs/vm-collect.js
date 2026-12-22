(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;
  const bar = (s,v,m,k=1) => `<div>${s}<div class="vm-track"><div class="vm-k${k}" style="width:${100*Math.min(1,v/m)}%"></div></div></div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-collect">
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

  window.TransformerLabs.register('vm-holes', root => {
    mount(root,[['请求格数',1,9,5],['对象 B',['存活','死亡']]],(n,b)=>{
      const heap=b?'AA.......CCC..DD':'AA...BB..CCC..DD';
      const start=heap.indexOf('.'.repeat(n)), gaps=heap.match(/\.+/g);
      return [note('清除后不移动对象。按地址首次适配，每格等大，斜纹为剩余洞。')+
        grid(8,[...heap].map((x,i)=>start>=0&&i>=start&&i<start+n?box('新',2):box(x,x==='.'?3:1))),
        `分配前空闲 ${gaps.join('').length} 格，最大连续 ${Math.max(...gaps.map(x=>x.length))} 格。`+(start<0?'无法放下。':`从偏移 ${start} 分配。`)];
    });
  });

  window.TransformerLabs.register('vm-copy', root => {
    mount(root,[['执行步骤',0,5,3],['对象 C',['存活','死亡']]],(t,c)=>{
      const src='AABBBCDD', live=c?'AD':'ACD', dst=[], map=[];
      const blocks=['AA','BBB','C','DD',''];
      blocks.slice(0,t).forEach((v,i)=>{
        if(v&&live.includes(v[0])){
          map.push(v[0]+' '+src.indexOf(v[0])+'→'+dst.length);
          dst.push(...v);
        }
      });
      return [note('A、D 存活，B 死亡，按地址复制。第 5 步统一修正引用并释放源区。两区偏移独立。')+
        '源区'+grid(8,[...src].map(x=>box(t===5?'·':x,t===5?0:'ABCD'.indexOf(x)<t?3:1)))+
        '目标区'+grid(8,list(8,i=>box(dst[i]||'·',dst[i]?2:0)))+note('转发 '+(map.join('，')||'空')),
        `已复制 ${dst.length} 格，目标余 ${8-dst.length} 格。${t===5?'源区 8 格可作下一轮目标。':'源区尚不能整体复用。'}`];
    });
  });

  window.TransformerLabs.register('vm-compact', root => {
    mount(root,[['前缀 A',['保留','清除']],['整理进度',0,4,2]],(a,t)=>{
      const mem=[...(a?'.....BB...CC.DDD':'AA...BB...CC.DDD')];
      let head=0,moved=0;
      const refs=[];
      ['A','B','C','D'].forEach((x,i)=>{
        if(a&&x==='A') return;
        const from=mem.indexOf(x), len=mem.filter(v=>v===x).length;
        if(i<t){
          mem.fill('.',from,from+len);
          mem.fill(x,head,head+len);
          if(head!==from) moved+=len;
          head+=len;
        }
        refs.push(box(x+' '+from+'→'+mem.indexOf(x),i<t?2:0));
      });
      return [note('按低地址向前滑动，地址从 0 开始。每步检查一个原块，死亡块跳过，假定每块一条外部引用。')+
        grid(8,mem.map((x,i)=>box(x,i<head?2:x==='.'?0:1)))+row(...refs),
        `已就位 ${head} 格，实际搬移 ${moved} 格。`+(t===4?`尾部连续空闲 ${16-head} 格。`:'原址已正确的块无需搬移。')];
    });
  });

  window.TransformerLabs.register('vm-workers', root => {
    mount(root,[['工作线程',1,6,3],['同步成本（每增一线程，毫秒）',0,4,1]],(n,c)=>{
      const loads=Array(n).fill(0), jobs=list(n,()=>[]);
      for(const v of [12,8,6,4,3,2]){
        const i=loads.indexOf(Math.min(...loads));
        loads[i]+=v;
        jobs[i].push(v);
      }
      const time=Math.max(...loads)+(n-1)*c;
      return [note('暂停期间，六个不可拆任务依次交给最早空闲线程。横条只计工作时间，单位毫秒。')+
        jobs.map((j,i)=>bar(`线程 ${i+1}　${j.join(' + ')} = ${loads[i]}`,loads[i],35,loads[i]===Math.max(...loads)?2:1)).join(''),
        `停顿 ${Math.max(...loads)} + ${(n-1)*c} = ${time} 毫秒，相对串行加速 ${(35/time).toFixed(2)} 倍。`];
    });
  });

  window.TransformerLabs.register('vm-regions', root => {
    mount(root,[['目标毫秒',4,25,14],['可复制 MiB',1,12,5],['排序',['净回收量 / 时间','净回收量']]],(ms,space,p)=>{
      const rs=[[1,8],[2,3],[3,4],[5,6],[4,3]].map(([live,cost],i)=>({live,cost,i,gain:8-live}));
      let time=6,copy=0,gain=0;
      const score=r=>r.gain/(p?1:r.cost);
      const picked=[];
      for(const r of [...rs].sort((a,b)=>score(b)-score(a))){
        if(time+r.cost>ms||copy+r.live>space) continue;
        picked.push(r.i);time+=r.cost;copy+=r.live;gain+=r.gain;
      }
      return [note('每区已用 8 MiB。年轻代固定 6 毫秒，另给老区复制空间。贪心跳过超预算项，仅模拟候选选择，目标不保证兑现。')+
        grid(2,rs.map(r=>{
          const rank=picked.indexOf(r.i);
          const cells=list(8,i=>`<i class="vm-k${i<r.live?1:3}"></i>`).join('');
          return box(`区 ${r.i} · ${r.cost} 毫秒<br>活 ${r.live} / 垃圾 ${r.gain}
            <span class="vm-region">${cells}</span>${rank<0?'留待下轮':'第 '+(rank+1)+' 个入选'}`,rank<0?0:2);
        }))+
        bar('预计停顿 '+time+' 毫秒',time,25,time>ms?3:1)+bar('搬移 '+copy+' MiB',copy,space,2),
        `顺序 ${picked.join(' → ')||'无'}，老区净回收 ${gain} MiB。`+(time>ms?'年轻代本身已超目标。':`还剩 ${ms-time} 毫秒预算。`)];
    });
  });

  window.TransformerLabs.register('vm-relocate', root => {
    mount(root,[['读取次数',0,6,3],['顺序',['交替访问','只读甲']]],(n,p)=>{
      const slots=[32,32], steps=[];
      let slow=0;
      for(let i=0;i<n;i++){
        const j=p?0:i%2, stale=slots[j]===32;
        if(stale) slow++;
        steps.push(box('甲乙'[j]+(stale?' 修复':' 快'),stale?1:2));
        slots[j]=88;
      }
      return [note('抽象单次重定位，旧地址 32 已转发至 88。首次命中旧引用就回写该槽，省略着色位和竞争。')+
        grid(2,slots.map((v,i)=>box('甲乙'[i]+' → '+v,v===32?3:2)))+
        row(box('旧址 32',3),'→',box('新址 88',2))+row(...steps),
        `查转发表 ${slow} 次，快路径 ${n-slow} 次。还有 ${2-slow} 个槽未修复。`];
    });
  });
})();
