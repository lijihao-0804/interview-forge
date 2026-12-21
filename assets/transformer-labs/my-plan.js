(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-plan-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-plan-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const bar = (name, n, max, state=1) => `<div>${name} · <b>${n}</b><div class="my-plan-track"><div class="my-plan-b${state}" style="width:${100*n/Math.max(1,max)}%"></div></div></div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-plan">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-plan-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-plan-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-slow', root => {
    mount(root,'同一分钟内两类订单查询，耗时固定。仅按严格超过阈值筛选，累计耗时允许并发重叠。',[
      ['慢阈值（毫秒）',0,250,100],['点查次数',100,1000,600]
    ],(limit,n)=>{
      const cost=n*5, max=Math.max(cost,2000);
      return [bar('点查 '+n+' × 5 毫秒',cost,max)+bar('报表 10 × 200 毫秒',2000,max)+
        grid(box('点查记录 '+(limit<5?n:0)+' 条',limit<5?2:0),box('报表记录 '+(limit<200?10:0)+' 条',limit<200?2:0)),
        `总耗时 ${cost+2000} 毫秒，慢日志遗漏 ${(limit>=5?cost:0)+(limit>=200?2000:0)} 毫秒。点查占 ${Math.round(100*cost/(cost+2000))}%。`];
    });
  });

  window.TransformerLabs.register('my-explain', root => {
    mount(root,'示例计划，非实测。1 万单中买家甲占 10%，其中已付占 20%。查甲已付订单及明细，按嵌套循环估算，每单一次明细索引查找。',[
      ['订单路径',['全表','买家索引','买家与支付联合索引']],['每单明细',1,10,4]
    ],(p,n)=>{
      const rows=[10000,1000,200][p], pct=[2,20,100][p], pass=rows*pct/100;
      const line=(...a)=>grid(...a.map(v=>box(v)));
      return [line('字段','订单','明细')+line('type',p?'ref':'ALL','ref')+line('key',['NULL','买家','买家支付'][p],'订单号')+
        line('rows',rows,n)+line('filtered',pct+'%','100%')+
        bar('外表估扫',rows,10000)+bar('外表传出',pass,10000,2)+bar('内表累计估扫',pass*n,10000),
        `${rows} × ${pct}% = ${pass} 单。内表每次 ${n} 行，共估扫 ${pass*n} 行，两表合计 ${rows+pass*n} 行。`];
    });
  });

  window.TransformerLabs.register('my-paging', root => {
    mount(root,'按（创建时间，主键）二级索引唯一有序，取含金额的 10 单，余量充足。普通方案逐项回表，延迟关联先取主键，游标已知上一页末尾二元键。忽略定位开销。',[
      ['跳过的百行数',0,100,20],['读取方式',['直接偏移','延迟关联','游标续读']]
    ],(n,p)=>{
      const off=n*100, total=off+10, scan=p===2?10:total, fetch=p?10:total;
      return [box(p===2?'从上一页末键之后定位':`LIMIT ${off}, 10`,1)+
        bar('扫描二级索引项',scan,total)+bar('回表取金额',fetch,total,3)+bar('交付订单',10,total,2),
        `丢弃 ${scan-10} 项，比直接偏移少回表 ${total-fetch} 次。${['偏移越深，无效取行越多。','仍要走过偏移段。','无法仅凭页码得到末键。'][p]}`];
    });
  });

  window.TransformerLabs.register('my-cursor', root => {
    mount(root,'静态数据按时间、主键均升序，每页三条，订单 2 至 5 同秒。数字为秒和订单号。',[
      ['第二页条件',['秒 > 2','秒 ≥ 2','（秒，号）>（2，3）']]
    ],p=>{
      const times=[1,2,2,2,2,3,4,5], ids=times.map((_,i)=>i+1);
      const second=ids.filter(id=>p===2?id>3:p?times[id-1]>=2:times[id-1]>2).slice(0,3);
      const missed=ids.filter(x=>x>3&&x<second[0]), dup=second.filter(x=>x<=3);
      const tile=x=>times[x-1]+'秒<br>单 '+x;
      return [note('第一页，末键（2，3）')+strip(ids.slice(0,3).map(tile),()=>1)+note('第二页')+
        grid(...second.map(x=>box(tile(x),x<=3?3:2)))+note('全序列 · × 跳过，↺ 重复')+
        [0,4].map(k=>grid(...ids.slice(k,k+4).map(x=>box(x+(missed.includes(x)?'×':dup.includes(x)?'↺':''),missed.includes(x)||dup.includes(x)?3:second.includes(x)?2:0)))).join(''),
        `漏 ${missed.length} 单，重复 ${dup.length} 单。${p===2?'主键打破同秒并列。':'时间本身不能唯一标记断点。'}`];
    });
  });
})();
