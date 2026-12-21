(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-trace">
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

  window.TransformerLabs.register('vm-roots', root => {
    mount(root,[['栈 → A',['保留','撤掉']],['静态字段 → C',['撤掉','保留']],['B → D',['保留','撤掉']]],(s,c,d)=>{
      const edges=[[1],d?[2]:[2,3],[1],[]], live=new Set();
      function visit(i){
        if(live.has(i)) return;
        live.add(i);
        edges[i].forEach(visit);
      }
      if(!s) visit(0);
      if(c) visit(2);
      const node=(i,x,y)=>`<g transform="translate(${x} ${y})">
        <rect x="-30" y="-16" width="60" height="32" rx="6"
          fill="var(--${live.has(i)?'success-soft':'soft'})" stroke="var(--${live.has(i)?'success':'muted'})"/>
        <text y="5">${'ABCD'[i]} ${live.has(i)?'活':'断'}</text></g>`;
      const down=(x,y,on)=>`<g transform="translate(${x} ${y})">${on?
        '<path d="M0 0V32m-5-6 5 6 5-6"/>':'<text y="20">×</text>'}</g>`;
      return [note('只追踪图中强边。静态字段所属类始终存活。× 表示引用已撤掉。')+
        `<svg class="vm-roots" viewBox="0 0 272 184" role="img" aria-label="根路径图，可达对象 ${[...live].map(i=>'ABCD'[i]).join('、')||'无'}">
          <text x="34" y="18">栈</text><text x="238" y="18">静态</text>
          ${down(34,24,!s)}${down(238,24,c)}
          ${node(0,34,76)}${node(1,136,76)}${node(2,238,76)}${node(3,136,158)}
          <path d="M65 76h38m-6-5 6 5-6 5 M167 69h38m-6-5 6 5-6 5 M207 83h-38m6-5-6 5 6 5"/>
          ${down(136,100,!d)}
        </svg>`,
        `可达 ${live.size} 个，可回收 ${4-live.size} 个。B 与 C 各有来自环内的入边，${live.has(1)?'且仍有根路径。':'但环内计数非零不能保活。'}`];
    });
  });

  window.TransformerLabs.register('vm-refs', root => {
    mount(root,[['保留方式',['弱引用','软引用','虚引用','强字段']],['额外强边',['无','有']],['软引用策略',['保留','清除']]],(r,s,p)=>{
      const keep=s||r===3||r===1&&!p;
      return [note('孤立的 8 MiB 目标，无终结器。引用包装器始终可达，假定本轮完成相应处理和入队，虚引用按现代 JDK。')+
        row(box('根',1),'→',box(['弱','软','虚','强'][r],1),keep?'→':'×',box('目标',keep?2:3))+
        note(r===1?(p?'软引用允许清除':'本轮保留软引用'):'当前没有软引用，软引用策略不参与判定。')+
        row(box(s?'根 ──强──→ 目标':'无旁路',s?2:0),box('队列 '+(keep?0:1),keep?0:1)),
        `可释放 ${keep?0:8} MiB。`+(r===2?'虚引用 get() 始终返回 null，入队不证明内存已经释放。':r===3?'强字段直接保活。':keep?'get() 仍可取得目标。':'引用已清除，get() 返回 null。')];
    });
  });

  window.TransformerLabs.register('vm-colors', root => {
    mount(root,[['取灰对象',['先进先出','后进先出']],['扫描次数',0,4,2]],(mode,t)=>{
      const q=['A'], done=[], edges={A:'BC',B:'D',C:'D',D:'B',E:''};
      for(let i=0;i<t;i++){
        const x=mode?q.pop():q.shift();
        done.push(x);
        for(const y of edges[x]) if(!done.includes(y)&&!q.includes(y)) q.push(y);
      }
      const node=x=>{
        const k=done.includes(x)?2:q.includes(x)?1:0;
        return box(x+' · '+'白灰黑'[k],k);
      };
      return [note('根只指向 A。白为未发现，灰为待扫，黑为已扫。D 还回指 B。')+
        row(node('A'))+grid(2,[box('↙'),box('↘'),node('B'),node('C'),box('↘'),box('↙')])+row(node('D'))+row(node('E'),'孤岛')+
        note('已扫 '+(done.join(' → ')||'空')+' ｜ 灰队列 '+(q.join('，')||'空')),
        `黑 ${t}，灰 ${q.length}，白 ${5-t-q.length}。`+(q.length?'仅白对象首次转灰时入队，尚不能回收白对象。':'只剩 E 未标记，可回收。')];
    });
  });

  window.TransformerLabs.register('vm-satb', root => {
    mount(root,[['新建 A → C',['是','否']],['删除 B → C',['是','否']],['写前屏障',['关闭','SATB']]],(a,b,s)=>{
      const logged=Boolean(!b&&s), marked=b||logged, reachable=!a||b;
      return [note('起点 A 黑、B 灰，都是根直接可达。白对象 C 原来只有 B 指向。两次写都发生在扫描 B 前。')+
        grid(2,[box('黑 A '+(a?'×':'↘ 新'),2),box('灰 B '+(b?'↙ 旧':'×'),1)])+
        row(box('写前队列 '+(logged?'C':'空'),logged?1:0),'→',box('扫描结束 C '+(marked?'黑':'白'),marked?2:3)),
        `旧值记录 ${+logged} 条。`+(reachable&&!marked?'漏标！A 已扫过，B 又失去了旧边。':!reachable&&marked?'C 已不可达，但快照保留它一轮，形成浮动垃圾。':marked?'C 仍可达且已标记。':'C 已不可达，未标记不会误收活对象。')];
    });
  });

  window.TransformerLabs.register('vm-cards', root => {
    mount(root,[['第二字段偏移（8 字节槽）',0,511,65],['卡大小',['512 字节','256 字节']]],(i,p)=>{
      const size=512>>p, pos=[48,i*8,1560], ids=pos.map(x=>Math.floor(x/size)), dirty=new Set(ids);
      return [note('老年代片段 4096 字节，起点卡对齐。三次写均指向年轻代，按字段地址记卡，只估算候选卡覆盖量。')+
        row(...pos.map((x,j)=>box(x+' → 卡 '+ids[j],1)))+
        grid(4,list(4096/size,j=>box(j+'号 '+(dirty.has(j)?'脏':'净'),dirty.has(j)?2:0))),
        `${dirty.size} 张脏卡，覆盖 ${size*dirty.size} 字节，缩小 ${100-100*dirty.size*size/4096}%。仍需检查卡中的实际引用。`];
    });
  });
})();
