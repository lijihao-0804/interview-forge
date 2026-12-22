(() => {
  'use strict';

  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i));
  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-tx-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-tx-row">${items.join('')}</div>`;
  const bar = (label, n, max, state = 'on') =>
    `<div class="pg-tx-bar"><span>${label}</span><span><i class="pg-tx-${state || 'base'}" style="width:${100*n/max}%"></i></span><b class="tl-num">${n}</b></div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-tx">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-tx-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-tx-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-snapshot', root => {
    mount(root,[['隔离级别',['Read Committed','Repeatable Read']],['B 提交',['两次读之间','第一次读前','第二次读后']]],(rr,when)=>{
      const first=when===1, second=rr?first:when!==2;
      const read=(label,v)=>row(cell(label),cell('V1 · 1000',v?'':'ok'),cell('V2 · 800',v?'ok':''));
      const steps=[read('读 1 · S1',first),read(rr?'读 2 · S1':'读 2 · S2',second)];
      steps.splice([1,0,2][when],0,row(cell('B 提交更新　1000 → 800','on')));
      return [note('时间向下，绿色是 A 的可见版本。A 不写入，首次读建立 S1。')+steps.join(''),
        `A 读到 ${first?800:1000} → ${second?800:1000}。${rr?'第二次仍按 S1 判断。':'第二条语句重新取快照。'}`];
    });
  });

  window.TransformerLabs.register('pg-locks', root => {
    mount(root,[['策略',['FOR UPDATE','SKIP LOCKED']],['进入事务数',1,3,3],['队首任务',['可领取','外部持锁']]],(skip,n,busy)=>{
      const owners=[busy?'外部':'','',''];
      let waits=0, got=0;
      const trace=list(n,i=>{
        const id='ABC'[i], j=skip?owners.indexOf(''):0;
        const wait=j>=0&&owners[j];
        if(wait) waits++;
        else if(j>=0){ owners[j]=id; got++; }
        return row(cell(id),...owners.map((_,k)=>cell(j<0||k<j?'跳过':k>j?'—':wait?'等待':'锁定',k===j?wait?'bad':'ok':'')));
      }).join('');
      return [note('三个 pending 任务按 ID 排序，每次 LIMIT 1，先前锁均未释放。')+
        row(...['请求','001','002','003'].map(x=>cell(x)))+trace+
        row(cell('持锁'),...owners.map(x=>cell(x||'空闲',x?'on':''))),
        `${got} 个取得行锁，${waits} 个等待，${n-got-waits} 个返回空集。${skip?'跳过已锁行不保证严格先到先得。':'队首冲突会阻塞后来的请求。'}`];
    });
  });

  window.TransformerLabs.register('pg-wal', root => {
    mount(root,[['断电步骤',1,5,4],['数据页写回',['延后','尽早']]],(step,early)=>{
      const durable=step>=2, commit=step>=3, page=step===5||early&&durable;
      return [note('本地同步提交示例。最早在步骤 2 写回，最迟在步骤 5。仅模拟一次 1000 → 800 更新，未刷盘内容全部丢失。靛蓝表示已到达，绿色表示已持久化或可见。')+
        row(...['更新','修改日志落盘','提交日志落盘','确认','页写回截止点'].map((x,i)=>cell(`${i+1}<br>${x}`,i<step?'on':'')))+
        row(cell('持久 WAL'),cell('UPDATE',durable?'ok':''),cell('COMMIT',commit?'ok':''))+
        row(cell('磁盘页'),cell(page?'含 V2':'仅 V1','on'))+
        row(cell('重启'),cell(!durable?'无修改可重放':page?'页已含修改':'重放生成 V2','on'),cell(commit?'V2 · 800':'V1 · 1000','ok')),
        `${step>=4?'客户端已收到确认。':'客户端未收到确认。'}${commit?'提交记录已持久化，更新可见。':'没有持久提交记录，即使页含 V2 也不可见。'}`];
    });
  });

  window.TransformerLabs.register('pg-replica', root => {
    mount(root,[['查询时刻 ms',0,100,45],['重放耗时 ms',5,60,30],['确认点',['本地落盘','同步从库落盘','remote_apply']]],(t,d,m)=>{
      const stages=[10,35,35+d], ack=stages[m];
      return [note('单个同步候选从库，固定传输与落盘时间，忽略回包延迟。条长表示所需时间，绿为已完成。')+
        stages.map((v,i)=>bar(['主库落盘','从库落盘','从库重放'][i],v,100,t>=v?'ok':'on')).join('')+bar('查询时刻',t,100,'bad'),
        `${t>=ack?'已确认':'尚未确认'}（${ack} ms）。从库新快照${t>=stages[2]?'能':'不能'}读到新 Agent。${t>=35&&t<stages[2]?'日志已落盘，仍需等待重放。':''}`];
    });
  });
})();
