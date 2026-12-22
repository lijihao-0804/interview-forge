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
    root.innerHTML = `<div class="jc-async"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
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

  window.TransformerLabs.register('jc-latch', root => {
    let counts=[0,0,0]
    lab(root,[['报告处理',['每次都倒数','按任务去重']]],unique=>{
      const done=counts.filter(Boolean).length,left=Math.max(0,3-(unique?done:counts.reduce((a,b)=>a+b)))
      return [lane('完成报告',seq(3,i=>box('甲乙丙'[i]+' × '+counts[i],counts[i])))+lane('剩余计数',slots(3,left,()=>1))+lane('等待者',box(left?'等待':'通过',!left)),
        `剩余计数 ${left}，实际完成 ${done}/3。${!left&&done<3?'门已提前打开。':'门闩不识别调用者身份，归零后不能复用。'}`,
        '每个任务首次报告算完成。切换规则按全部报告重新计算，去重由业务层实现。']
    },{'甲报告':()=>counts[0]++,'乙报告':()=>counts[1]++,'丙报告':()=>counts[2]++})
  });

  window.TransformerLabs.register('jc-barrier', root => {
    let round=1,arr=[],broken=false,passed=0
    const arrive=i=>()=>{arr.push(i);if(arr.length===3){arr=[];round++;passed++}}
    lab(root,[],()=>[
      lane('第 '+round+' 代',seq(3,i=>box('甲乙丙'[i]+(broken?' ×':arr.includes(i)?' ✓':' …'),arr.includes(i))))+
      lane('屏障',box(broken?'已破损':'还差 '+(3-arr.length)+' 人',!broken)),
      `累计通过 ${passed} 轮，当前等待 ${arr.length} 人。${broken?'超时者收到超时异常，其余等待者收到屏障破损异常。':'最后一人到达就放行整组并自动换代。'}`,
      '只在破损后允许重建，假定所有人均已处理异常并重新参加。',[...Array.from({length:3},(_,i)=>broken||arr.includes(i)),!arr.length,!broken]
    ],{'甲到达':arrive(0),'乙到达':arrive(1),'丙到达':arrive(2),'一人超时':()=>{broken=true;arr=[]},'重建屏障':()=>{broken=false;round++}})
  });

  window.TransformerLabs.register('jc-permits', root => {
    lab(root,[['许可数',1,6,3],['占用毫秒',10,100,50],['任务总数',6,12,12]],(k,d,n)=>{
      const waves=Math.ceil(n/k)
      return [seq(k,i=>lane(`许可 ${i+1}`,`<div class="jc-waves" style="--jc-n:${waves}">${seq(waves,j=>j*k+i<n?box(j*k+i+1,true):'')}</div>`))+
        bar('总毫秒',waves*d,2400),
        `峰值同时执行 ${k} 项，分 ${waves} 批，耗时 ${waves*d} 毫秒。持续饱和时约 ${Math.round(k*1000/d)} 项/秒。`,
        '每项占一个许可，完成立即归还。编号按先到先服务排列，列代表等长批次，忽略调度成本。']
    })
  });

  window.TransformerLabs.register('jc-future', root => {
    lab(root,[['用户查询（毫秒）',10,100,60],['库存查询（毫秒）',10,100,40],['编排',['独立并行后合并','库存依赖用户']]],(a,b,s)=>{
      const t=s?a+b:Math.max(a,b)
      return [bar('用户',a,210)+bar('库存',b,210,s?a:0)+bar('合并',10,210,t),
        `总耗时 ${t+10} 毫秒，比串行节省 ${a+b-t} 毫秒。${s?'第二阶段在第一阶段完成后才启动。':`较快分支等待 ${Math.abs(a-b)} 毫秒。`}`,
        '时间轴共 210 毫秒，合并固定 10 毫秒。有足够执行线程，无排队和异常。并行时两个任务已独立启动。']
    })
  });

  window.TransformerLabs.register('jc-recover', root => {
    lab(root,[['上游',['失败','返回 80']],['处理',['仅观察完成','加价前恢复','加价后恢复']],['兜底值',0,60,30]],(ok,p,v)=>{
      const runs=ok||p===1,base=ok?80:v,out=runs?base+10:p===2?v:'异常'
      return [lane('源阶段',box(ok?'80':'异常'))+lane('加价前',box(!ok&&p===1?'恢复为 '+v:'原样传递',!ok&&p===1))+
        lane('加价阶段',box(runs?base+' + 10':'跳过',runs))+lane('最终阶段',box(out,true)),
        `加价运行 ${+!!runs} 次，恢复运行 ${+(!ok&&!!p)} 次。${out==='异常'?'最终仍异常完成。':'结果为 '+out+'。'}`,
        '观察使用正常返回的 whenComplete，恢复使用 exceptionally，加价使用 thenApply。假定回调自身不抛错。']
    })
  });

  window.TransformerLabs.register('jc-steal', root => {
    let q=[8,5,3,2,1],a=0,b=0
    lab(root,[],()=>[
      lane('窃取端 → 本地端',chain(...q))+bar('本地负载',a,19)+bar('窃取负载',b,19),
      `已分配负载差 ${Math.abs(a-b)}，${q.length?'剩余 '+q.length+' 项待分配。':'两人并行需 '+Math.max(a,b)+' 个时间单位。'}`,
      '默认后进先出模式的简化示意。数字是耗时，先分配再并行执行，不模拟运行时窃取时机。',[!q.length,!q.length]
    ],{'本地取尾':()=>a+=q.pop(),'同伴窃头':()=>b+=q.shift()})
  });
})();
