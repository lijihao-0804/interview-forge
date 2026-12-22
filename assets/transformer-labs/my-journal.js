(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-journal-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-journal-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const bar = (name, n, max, state=1) => `<div>${name} · <b>${n}</b><div class="my-journal-track"><div class="my-journal-b${state}" style="width:${100*n/Math.max(1,max)}%"></div></div></div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-journal">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-journal-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-journal-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-wal', root => {
    mount(root,'三个独立库存页各修改一次，数字是修改结束的日志序号。仅检查 WAL 必要条件，合格页立即写回，忽略其他刷页限制。',[
      ['已持久化日志序号',0,100,50]
    ],lsn=>{
      const pages=[20,60,90], n=pages.filter(x=>x<=lsn).length;
      return [bar('持久化前沿',lsn,100,2)+pages.map((x,i)=>bar('页 '+(i+1)+(x<=lsn?' 可写回':' 等日志'),x,100,x<=lsn?2:3)).join(''),
        `可写回 ${n} 页，仍有 ${3-n} 张脏页。${n<3?'下一页还差 '+(pages[n]-lsn)+' 个日志序号单位。':'日志已覆盖全部修改。'}`];
    });
  });

  window.TransformerLabs.register('my-replay', root => {
    mount(root,'同一库存页初始 10，甲扣 2 已提交，乙再扣 3。两次修改的 redo 与所需 undo 均已持久化，忽略页损坏。只计两条数据修改。',[
      ['磁盘页',['尚未刷页','已刷甲','已刷甲乙']],['乙状态',['未提交','已提交']]
    ],(page,done)=>{
      const qty=[10,8,5];
      return [box('磁盘库存 '+qty[page])+grid(...[1,2].map(i=>box((i===1?'甲 −2':'乙 −3')+'<br>'+(i<=page?'跳过':'重做'),i<=page?0:1)))+
        box('↓ 重做到 5',1)+box(done?'保留乙 → 5':'撤销乙 +3 → 8',done?2:3),
        `重做 ${2-page} 次，撤销 ${1-done} 次，最终 ${done?5:8} 件。刷页进度改变恢复工作量，提交状态决定结果。`];
    });
  });

  window.TransformerLabs.register('my-xid', root => {
    mount(root,'开启 binlog，双 1 持久化设置。内部两阶段提交，单笔订单扣 2 件，初始 8。只考虑完整事务及其 XID，复制端最终回放有效日志。',[
      ['断电点',['准备前','准备已落盘','二进制日志写了一半','完整事务已落盘','提交标记已落盘']]
    ],t=>{
      const ok=t>=3, qty=ok?6:8;
      return [note('沿时间向右 · 虚线表示残缺')+
        strip(['准备','部分写入','完整 XID','提交'],(_,i)=>i+1>t?0:i===1&&t===2?3:1)+
        grid(box('重做日志<br>'+(!t?'无准备':t===4?'已提交':'已准备'),t?1:0),box('二进制日志<br>'+(ok?'XID 42':t===2?'尾部截断':'无事务'),ok?2:3))+
        grid(box('恢复后 '+qty,2),box('复制后 '+qty,2)),
        `${['未准备，撤销未提交修改','找不到对应事务，回滚','残尾无有效 XID，回滚','匹配 XID，补提交','提交已持久化'][t]}。生效 ${+ok} 笔。`];
    });
  });

  window.TransformerLabs.register('my-lag', root => {
    mount(root,'每秒主库提交 6 单，持续 5 秒后停写。按提交顺序，每秒先发送再回放，忽略固定时延。序号即累计笔数。',[
      ['传输（单/秒）',1,8,5],['回放（单/秒）',1,8,3],['第几秒末',1,30,6]
    ],(net,apply,t)=>{
      const total=Math.min(30,t*6), sent=Math.min(total,t*net), done=Math.min(sent,t*apply);
      const finish=Math.ceil(30/Math.min(6,net,apply));
      const end=Math.max(t,finish);
      const curve=(rate,color,dash)=>`<polyline points="${seq(end+1,i=>
        (8+284*i/end)+','+(98-3*Math.min(30,i*rate))).join(' ')}" fill="none" stroke="var(--${color})" stroke-width="3" stroke-dasharray="${dash}"/>`;
      return [note('累计笔数 0 至 30 · 实线为主库，虚线为副本已回放，竖线为观察时刻')+
        `<svg aria-hidden="true" width="100%" viewBox="0 0 300 124">
          <path d="M8 8V98H292" fill="none" stroke="currentColor"/>
          ${curve(6,'brand','none')}${curve(Math.min(6,net,apply),'success','6 4')}
          <path d="M${8+284*t/end} 4v98" stroke="currentColor"/>
          <text x="8" y="117" fill="currentColor">0 秒</text>
          <text x="292" y="117" text-anchor="end" fill="currentColor">${end} 秒</text>
        </svg>`+
        bar('主库已提交',total,30)+bar('副本已收到',sent,30)+bar('副本可读至',done,30,2)+
        grid(box('待发送 '+(total-sent),1),box('待回放 '+(sent-done),3)),
        `副本少 ${total-done} 单。停写后需 ${finish-5} 秒追平全部 30 单。${done<total?'此时读最新订单应走主库或等待对应位点。':'此秒末无积压。'}`];
    });
  });
})();
