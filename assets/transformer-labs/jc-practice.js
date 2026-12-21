(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i)).join('');
  const box = (label, active=false) => `<span class="jc-cell${active?' jc-on':''}">${label}</span>`;
  const lane = (label, content) => `<div class="jc-line"><b>${label}</b><div>${content || '—'}</div></div>`;
  const chain = (...items) => items.map(v => box(v)).join(' → ');
  const slots = (n, used, f=i=>i+1) => seq(n, i=>box(i<used?f(i):'·',i<used));
  const bar = (name, value, max, offset=0) => lane(name, `<div class="jc-track"><div style="margin-left:${100*offset/max}%;width:${100*value/max}%"></div></div><strong>${value}</strong>`);

  // 保留控件焦点。选择项传序号，动作按钮只改变本次挂载的局部状态。
  function lab(root, fields, draw, actions={}) {
    root.innerHTML = `<div class="jc-practice"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
      `<label>${name} ${Array.isArray(a)
        ? '<select>'+a.map((t,i)=>'<option value="'+i+'">'+t+'</option>').join('')+'</select>'
        : '<b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">'}</label>`
    ).join('')}${Object.keys(actions).map(t=>'<button type="button">'+t+'</button>').join('')}</div>
    <div class="jc-view"></div><div class="tl-result" aria-live="polite"></div><div class="tl-note"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    const buttons = [...root.querySelectorAll('button')];
    function update() {
      const [graph, result, note, disabled=[]] = draw(...inputs.map(el=>{
        if(el.type==='range') el.previousElementSibling.textContent=el.value;
        return Number(el.value);
      }));
      root.querySelector('.jc-view').innerHTML=graph;
      root.querySelector('.tl-result').textContent=result;
      root.querySelector('.tl-note').textContent=note;
      buttons.forEach((el,i)=>el.disabled=disabled[i]||false);
    }
    inputs.forEach(el=>el.addEventListener('input',update));
    buttons.forEach((el,i)=>el.addEventListener('click',()=>{ Object.values(actions)[i](); update(); }));
    update();
  }

  window.TransformerLabs.register('jc-cycle', root => {
    let edges=[false,false,false],released=false
    lab(root,[],()=>{
      const cycle=edges.every(Boolean),n=edges.filter(Boolean).length
      return [ `<svg class="jc-cycle" viewBox="0 0 240 172" role="img" aria-label="箭头从等待者指向持锁者">
          ${['M145 41 L188 113 l-10 -5 m10 5 l1 -11','M175 137 H65 l9 -6 m-9 6 l9 6','M52 113 L95 41 l-1 11 m1 -11 l-10 5'].map((d,i)=>edges[i]?'<path d="'+d+'"/>':'').join('')}
          ${seq(3,i=>`<g transform="translate(${[120,204,36][i]} ${[25,137,137][i]})"><circle r="23"/><text y="5">${'甲乙丙'[i]}·${released&&i===2?'无':i+1}</text></g>`)}
        </svg><div>${seq(3,i=>`<div>${box('甲乙丙'[i]+' 持 '+(released&&i===2?'无':i+1),edges[i])}${edges[i]?' → 等 '+((i+1)%3+1)+' → '+'乙丙甲'[i]:released&&i===1?' → 可取 3':' · 无等待'}</div>`)}</div>`+
        lane('环路',cycle?chain('甲','乙','丙','甲'):box('未闭合')),
        `等待边 ${n} 条，环 ${+cycle} 个。${cycle?'若都无限等待就会死锁。':released?'丙释放后，乙可继续竞争。':'尚有线程能继续执行。'}`,
        '每人已持一把独占锁。超时分支假定丙使用限时尝试，并在失败后主动释放已持锁。',[edges[0],edges[1]||released,edges[2]||released,!edges[2]]
      ]
    },{'甲要锁 2':()=>edges[0]=true,'乙要锁 3':()=>edges[1]=true,'丙要锁 1':()=>edges[2]=true,'丙超时并释放':()=>{released=true;edges[1]=edges[2]=false}})
  });

  window.TransformerLabs.register('jc-livelock', root => {
    lab(root,[['甲重试周期',2,6,3],['乙重试周期',2,6,3],['观察拍数',4,12,9]],(a,b,n)=>{
      let done=[false,false],paths=['',''],clashes=0
      for(let i=0;i<n;i++){
        const tries=[a,b].map((p,j)=>!done[j]&&i%p===0),both=tries.every(Boolean)
        if(both)clashes++
        tries.forEach((t,j)=>{
          paths[j]+=box(t?both?'退':'成':'·',t&&!both)
          if(t&&!both)done[j]=true
        })
      }
      return [seq(2,i=>lane('甲乙'[i],`<div class="jc-ticks" style="--jc-n:${n}">${paths[i]}</div>`)),
        `同时退让 ${clashes} 次，完成 ${done.filter(Boolean).length}/2。${a===b?'保持同步就会不断活动却没有进展。':'错开的尝试能独占资源。'}`,
        '第一拍同时尝试。相撞则双方立即放下各自资源，单独尝试一拍内完成，点表示未尝试。']
    })
  });

  window.TransformerLabs.register('jc-carriers', root => {
    lab(root,[['载体数',1,6,3],['先阻塞的任务',1,6,3],['阻塞条件',['旧版同步块内','旧版同步块外','新版同步块内']]],(k,n,p)=>{
      const held=p===0?Math.min(k,n):0,free=k-held
      return [lane('载体',seq(k,i=>box((i+1)+(i<held?' 被占':' 可用'),i>=held)))+lane('已卸载等待',slots(p?n:0,p?n:0))+
        lane('尚未开始阻塞',slots(p?0:n-held,p?0:n-held)),
        `${held} 个载体被钉住，新来的计算任务最多可立即使用 ${free} 个。${free?'卸载或空闲可留出调度空间。':'所有载体都在等阻塞结束。'}`,
        '旧版指 JDK 21–23，新版取 JDK 24。各任务持不同监视器并睡眠，块外不持锁。固定载体数，忽略本地调用等其他钉住来源。']
    })
  });

  window.TransformerLabs.register('jc-capacity', root => {
    lab(root,[['处理器核数',1,12,8],['数据库等待毫秒',10,150,90],['线程数',1,200,80],['连接数',1,100,20]],(c,w,t,d)=>{
      const bounds=[100*c,1000*t/(10+w),1000*d/w],min=Math.min(...bounds),labels=['处理器','线程','连接']
      return [bounds.map((v,i)=>bar(labels[i],Math.floor(v),Math.max(...bounds))).join(''),
        `按满核估算需 ${Math.ceil(c*(1+w/10))} 条线程。吞吐最多约 ${Math.floor(min)} 项/秒，受${labels.filter((_,i)=>bounds[i]===min).join('和')}限制。`,
        '每项计算 10 毫秒，再独占一个连接等待。图示各自吞吐上界，忽略调度与排队成本，实际配置需压测。']
    })
  });

  window.TransformerLabs.register('jc-backlog', root => {
    lab(root,[['每秒到达',5,40,25],['初始每秒处理',5,40,15],['扩容增量',0,25,15],['缓冲上限',10,80,30]],(a,c,x,k)=>{
      let q=0,lost=0,graph='',done=0
      for(let i=1;i<=6;i++){
        const served=Math.min(q+a,c+(i>=3?x:0))
        done+=served
        const excess=Math.max(0,q+a-served-k)
        lost+=excess;q=Math.min(k,q+a-served)
        graph+=bar(`${i} 秒 · 拒 ${excess}`,q,k)
      }
      return [graph,`到达 ${6*a} = 完成 ${done} + 积压 ${q} + 拒绝 ${lost}。${c+x>a?'扩容后有余量消化积压。':c+x===a?'供需持平，已有积压不会减少。':'扩容后仍过载，满队列会掩盖需求增长。'}`,
        '每条表示秒末排队量。均匀流量，先用当秒处理能力抵扣，再缓冲剩余请求，超过容量即拒绝。']
    })
  });
})();
