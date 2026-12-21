(() => {
  'use strict';

  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i));
  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-app-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-app-row">${items.join('')}</div>`;
  const bar = (label, n, max, state = 'on') =>
    `<div class="pg-app-bar"><span>${label}</span><span><i class="pg-app-${state || 'base'}" style="width:${100*n/max}%"></i></span><b class="tl-num">${n}</b></div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-app">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-app-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-app-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-pool', root => {
    mount(root,[['max_overflow',0,10,5],['每批持有秒数',1,10,4],['pool_timeout 秒',1,30,15],['进程数',1,6,4]],(extra,d,timeout,w)=>{
      const cap=10+extra;
      let served=0;
      const plot=list(Math.ceil(100/cap),i=>{
        const n=Math.min(cap,100-cap*i), start=i*d, ok=start<timeout;
        if(ok) served+=n;
        return bar(ok?`${start} s 取到`:'超时',n,20,ok?i?'on':'ok':'bad');
      }).join('');
      return [note('单进程 pool_size = 10，100 个任务同时到达，按批复用。绿为立即取得，蓝为等待后取得，橙为超时（同秒先超时）。')+plot,
        `首批 ${cap} 个，等待后成功 ${served-cap} 个，超时 ${100-served} 个。${w} 个独立池的潜在上限为 ${w*cap} 条连接。`];
    });
  });

  window.TransformerLabs.register('pg-loading', root => {
    mount(root,[['Agent 数',1,100,100],['每个 Agent 的运行数',0,8,3],['每次往返 ms',1,20,5]],(n,k,d)=>{
      const queries=[1+n,2,1], rows=[n+n*k,n+n*k,n*Math.max(1,k)];
      const chart=a=>a.map((v,i)=>bar(['懒加载','selectinload','joinedload'][i],v,Math.max(...a),i===1?'ok':'on')).join('');
      return [note('遍历所有集合，Session 无缓存，IN 一批完成。上图为 SQL 次数，下图为返回的原始行数。')+
        chart(queries)+note('结果行 · 含父查询')+chart(rows),
        `仅往返耗时依次为 ${queries.map(x=>x*d).join(' / ')} ms。外连接多传 ${rows[2]-n} 份重复父字段，ORM 去重发生在传输后。`];
    });
  });

  window.TransformerLabs.register('pg-inbox', root => {
    mount(root,[['首次故障',['提交后 ACK 前','提交前','无故障']],['消费方式',['同事务 Inbox','直接累加']],['最多投递次数',1,4,2]],(fault,plain,n)=>{
      let balance=0,ack=false;
      const log=list(n,i=>{
        if(ack) return '';
        const rollback=!i&&fault===1, duplicate=!plain&&balance>0;
        if(!rollback&&!duplicate) balance+=10;
        ack=i>0||fault===2;
        return row(cell(`#${i+1}`),cell(rollback?'回滚':duplicate?'重复':'提交',rollback?'bad':'on'),cell(`+${rollback||duplicate?0:10}`,duplicate?'':'ok'),cell(ack?'ACK':'失联',ack?'ok':'bad'));
      }).join('');
      return [note('同一 event_id 每次尝试增加 10 积分。仅首次可能失败，ACK 后停止重投。')+
        log+bar('总增量',balance,20,balance>10?'bad':'ok'),
        `${ack?'已确认':'仍待重投'}，业务生效 ${balance/10} 次。${plain?'缺少去重时，确认丢失可能重复计分。':'登记和加分共同提交或回滚，重复事件只确认。'}`];
    });
  });
})();
