(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const list = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-votes"><div class="tl-controls">' +
      fields.map(([name,a,b,v]) => '<label>' + name + (typeof a === 'string'
        ? '<select>' + a.split('|').map((s,i) => '<option value="'+i+'">'+s+'</option>').join('') + '</select>'
        : ' <b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">') + '</label>').join('') +
      Object.keys(actions).map(s => '<button type="button">'+s+'</button>').join('') +
      '</div><div class="dist-view"></div><div class="tl-result" aria-live="polite"></div></div>';
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.dist-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input', update));
    root.querySelectorAll('button').forEach((el,i) => el.addEventListener('click', () => {
      Object.values(actions)[i]();
      update();
    }));
    update();
  }

  window.TransformerLabs.register('dist-sync', root => {
    mount(root,[['写确认','仅主库|任意两份|全部三份'],['发起后毫秒',0,100,30]],(w,t)=>{
      const disk=[5,20,65], apply=[5,45,90];
      return [note('主库先落盘，再并行复制。忽略回程。深条到落盘点，细线末端才可读，竖线为当前时刻。')+
        disk.map((d,i)=>`${'甲乙丙'[i]} · ${d} 落盘 / ${apply[i]} 应用 · ${t>=apply[i]?'已付':'待付'}`+
        `<div class="dist-sync"><div style="width:${apply[i]}%"><div style="width:${100*d/apply[i]}%"></div></div><i style="left:${t}%"></i></div>`).join(''),
        `第 ${disk[w]} 毫秒确认，当前${t>=disk[w]?'已确认':'等待中'}。${disk.filter(v=>v<=t).length} 份落盘，${apply.filter(v=>v<=t).length} 份可读新值。同步落盘仍可能早于应用。`];
    });
  });

  window.TransformerLabs.register('dist-history', root => {
    mount(root,[['读取起点',0,8,6],['读到','待付|已付']],(t,v)=>{
      const ok=v?t+2>3:t<6;
      return [note('初值待付，只有一次写。端点相接按前一操作先完成处理，每次操作须在区间内瞬时生效。')+
        bar('写为已付 · 3 至 6',3,10,3)+bar(`读${v?'已付':'待付'} · ${t} 至 ${t+2}`,2,10,t)+
        row(box(v?'写':'读',ok),box(ok?'→':'顺序冲突'),box(v?'读':'写',ok)),
        ok?'存在合法顺序。重叠操作可按返回值安排先后。':v?'读已结束，写还没开始，不能读到未来值。':'写已完成才发起读，返回旧值违反线性一致性。'];
    });
  });

  window.TransformerLabs.register('dist-partition', root => {
    mount(root,[['甲乙侧','已确认售出|无人下单'],['丙侧查询','返回有票|返回售罄|等待恢复']],(a,b)=>{
      const correct=b===1-a;
      return [note('分区持续，丙仍在运行。甲乙有权提交，丙只知道初值为 1。查询晚于左侧操作。')+
        `<div class="dist-cut">${row(box('甲<br>'+a,true),box('乙<br>'+a,true))}${box('丙<br>1')}</div>`+
        row(box('应答 '+a),box(b===2?'无返回':'实答 '+(1-b),correct)),
        b===2?'若分区不恢复，丙侧请求不能完成，失去可用性。':`${correct?'本次猜对':'本次读错'}。固定这个回答，两种历史中只满足 1 种。丙看不到区分历史的消息。`];
    });
  });

  window.TransformerLabs.register('dist-overlap', root => {
    mount(root,[['写副本数',1,5,3],['读副本数',1,5,2]],(w,r)=>{
      const k=Math.max(0,r+w-5);
      return [note('固定五台，写从左选、读从右选。仅一次已完成写，持久保存，读取选最大版本。')+
        row(...list(5,i=>box('甲乙丙丁戊'[i],i<w&&i>=5-r)))+
        row(...list(5,i=>box(i<w?'写新':'旧',i<w)))+
        row(...list(5,i=>box(i>=5-r?'读取':'·',i>=5-r))),
        `最少相交 ${k} 台。${k?'必有新版本':'这组读会漏掉写'}，至少读 ${6-w} 台才有保证。交集本身不能解决并发写排序。`];
    });
  });

  window.TransformerLabs.register('dist-elect', root => {
    mount(root,[['甲末项任期',2,4,2],['甲末项索引',4,9,9],['隔离','无|乙|丙']],(t,n,x)=>{
      const logs=[[t,n],[3,6],[3,7]];
      const votes=logs.map(([u,m],i)=>!i||i!==x&&(t>u||t===u&&n>=m));
      const total=votes.filter(Boolean).length;
      return [note('任期 5 首轮，甲自投，其余未投。各行只画末项位置，数字是末项任期。')+
        logs.map(([u,m],i)=>'甲乙丙'[i]+' · '+(votes[i]?'赞成':i===x?'失联':'拒绝')+
          row(...list(9,j=>box(j===m-1?u:j<m?'·':'',j===m-1)))).join(''),
        `${total} / 3 票，${total>=2?'达到多数':'未当选'}。先比末项任期，相同才比索引。这里独立测试投票条件，未模拟完整日志。`];
    });
  });

  window.TransformerLabs.register('dist-barrier', root => {
    mount(root,[['本地已应用',3,8,5],['本轮联系','多数响应|仅自己'],['本任期条目','已有提交|尚未提交']],(a,x,y)=>{
      const ready=!x&&!y&&a===8;
      return [note('简化 Raft 安全读。读请求到达时记录提交位置 8，此后没有新写。')+
        row(box('本任期<br>'+(y?'待提交':'已提交'),!y),box('新心跳<br>'+(x?'1/3':'2/3'),!x),box('应用<br>'+a+'/8',a===8))+
        bar('状态机追赶',a,8),
        ready?'三项满足，可以从状态机读取位置 8 的结果。':`暂缓答复。${y?'先提交本任期条目，重新取读位置。':x?'需在本轮确认领导权。':`还差 ${8-a} 条已提交日志未应用。`}`];
    });
  });
})();
