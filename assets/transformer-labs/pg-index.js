(() => {
  'use strict';

  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i));
  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-index-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-index-row">${items.join('')}</div>`;
  const bar = (label, n, max, state = 'on') =>
    `<div class="pg-index-bar"><span>${label}</span><span><i class="pg-index-${state || 'base'}" style="width:${100*n/max}%"></i></span><b class="tl-num">${n}</b></div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-index">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-index-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-index-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-tree', root => {
    mount(root,[['下界',5,85,35],['区间跨度',0,60,25]],(lo,d)=>{
      const hi=lo+d, keys=[[10,20],[30,40,50],[60,70,80]], page=x=>x<30?0:x<60?1:2;
      const hits=[];
      const branches = list(3,i => `<path d="M150 0 L${50+100*i} 32" stroke="var(--${i===page(lo)?'brand':'line'})" stroke-width="${i===page(lo)?3:1}"/>`);
      return [note('闭区间，沿实线高亮路径定位首个叶页，再向右扫描。绿色为命中键，忽略额外边界探测。')+
        row(cell('根　30 │ 60','on'))+
        `<svg aria-hidden="true" viewBox="0 0 300 32" preserveAspectRatio="none" width="100%" height="32">${branches.join('')}</svg>`+
        row(...keys.map((leaf,i)=>`<div>`+row(cell(`叶 ${i+1}${i>=page(lo)&&i<page(hi)?' →':''}`,i>=page(lo)&&i<=page(hi)?'on':''))+
          leaf.map(x=>{
          const hit=x>=lo&&x<=hi;
          if(hit) hits.push(x);
          return row(cell(x,hit?'ok':''));
        }).join('')+'</div>')),`[${lo}, ${hi}] 由叶 ${page(lo)+1} 开始，覆盖 ${page(hi)-page(lo)+1} 页，命中 ${hits.length} 个键。`];
    });
  });

  window.TransformerLabs.register('pg-prefix', root => {
    mount(root,[['tenant_id',['1001','不限','1002']],['status',['running','failed','不限']]],(t,s)=>{
      let scan=0,hits=0;
      const view=list(2,i=>['failed','running'].map((status,j)=>{
        const hit=(t===1||t===i*2)&&(s===2||s===1-j), visit=t===1||hit;
        if(visit) scan+=3;
        if(hit) hits+=3;
        return row(cell(`${1001+i}<br>${status}`,visit?'on':''),...list(3,k=>cell(`12-${13-k}`,hit?'ok':visit?'on':'')));
      }).join('')).join('');
      return [note('按租户、状态、时间排列（仅时间降序）。靛蓝为扫描范围，绿色日期为命中项。')+view,
        `扫描 ${scan} 项，命中 ${hits} 项。${t===1?'无租户前缀，本例顺扫整个索引，不模拟 Skip Scan。':'已知租户，可直接定位连续区间。'}`];
    });
  });

  window.TransformerLabs.register('pg-plan', root => {
    mount(root,[['估算行数',1,200,120],['实际行数',1,200,118],['随机访问单价',1,6,3]],(estimate,actual,cost)=>{
      const idx=n=>10+n*cost, seq=400, chosen=idx(estimate)<seq;
      const compare=(label,n)=>note(label)+bar('Seq Scan',seq,1210)+bar('Index Scan',idx(n),1210,idx(n)<seq?'ok':'bad');
      const loss=(chosen?idx(actual):seq)-Math.min(idx(actual),seq);
      return [note('示意成本单位，非毫秒。全扫 400 页，每个匹配行独占一页，索引启动 10，忽略缓存和其他路径。')+
        compare('计划阶段 · 按估算选较小值',estimate)+compare('执行后 · 用实际行数复算',actual),
        `选择 ${chosen?'Index Scan':'Seq Scan'}。索引成本 = 10 + 行数 × ${cost}。${loss?`按实际行数多花 ${loss} 单位。`:'所选路径仍为最低成本之一。'}`];
    });
  });

  window.TransformerLabs.register('pg-cursor', root => {
    mount(root,[['已读页数',1,4,2],['头部新增',0,3,1]],(p,n)=>{
      const last=20-3*p, all=list(20+n,i=>20+n-i);
      const strip=(label,ids)=>row(cell(label),...ids.map(id=>cell(id,id>last?'bad':'ok')));
      return [note('每页 3 行，时间随 ID 递增。虚线为已读 ID，绿色为新读到的旧列表记录。')+
        row(cell('上页'),...list(3,i=>cell(last+3-i,'on')))+strip('偏移',all.slice(3*p,3*p+3))+strip('游标',all.filter(i=>i<=last).slice(0,3))+
        bar('偏移遍历',3*p+3,15)+bar('游标遍历',3,15,'ok'),
        `偏移重复 ${n} 行。游标从 ID ${last+1} 之后继续。假设有匹配索引，只计定位后遍历的条目。`];
    });
  });
})();
