(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-locks-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-locks-b${state}">${value}</div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-locks">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-locks-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-locks-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-intent', root => {
    mount(root,'只考察 InnoDB 表意向和记录锁兼容性，忽略元数据锁与排队。甲锁库存 1，乙请求行锁或显式表锁。',[
      ['甲记录锁',['排他 X','共享 S']],['乙申请',['行排他 X','行共享 S','表共享 S','表排他 X']],['乙目标（行锁时）',1,2,2]
    ],(s,b,id)=>{
      const table=b>=2, blocked=table&&(b===3||!s), conflict=!table&&id===1&&!(s&&b===1);
      return [grid(box('甲已持有'),box('乙请求'))+
        grid(box('表 '+(s?'IS':'IX'),1),box('表 '+['IX','IS','S','X'][b],blocked?3:2))+
        [1,2].map(i=>grid(box('库存 '+i+(i===1?s?' · S':' · X':' · 空'),i===1?1:0),
          box(!table&&i===id?b?'申请 S':'申请 X':'—',!table&&i===id?conflict?3:2:0))).join(''),
        blocked?'第 1 关等待，表锁与甲的意向锁冲突。':conflict?'第 2 关等待，表意向兼容，但同一行存在排他请求。':`通过 ${table?1:2} 关，乙可获锁。`];
    });
  });

  window.TransformerLabs.register('my-interval', root => {
    mount(root,'RR 主键仅有 10、20、30。前两种是唯一等值 FOR UPDATE，第三种只考察范围扫描中的一把临键锁。乙更新已有键或插入空位。',[
      ['甲已持有',['查 20 命中','查 15 缺失','临键锁 (10,20]']],['乙目标',5,35,15]
    ],(mode,x)=>{
      const record=x%10===0, locks=v=>v===20?mode!==1:v>10&&v<20&&mode!==0;
      const axis=v=>100*(v-5)/30;
      return [`<svg width="100%" viewBox="0 0 300 70" aria-hidden="true">
        <path d="M15 33H285" stroke="currentColor"/>
        ${mode?'<path d="M63 33H147" stroke="var(--brand)" stroke-width="7"/>':''}
        ${[10,20,30].map(v=>`<circle cx="${15+axis(v)*2.7}" cy="33" r="5" fill="${locks(v)?'var(--brand)':'var(--panel)'}" stroke="currentColor"/><text x="${15+axis(v)*2.7}" y="59" text-anchor="middle" fill="currentColor">${v}</text>`).join('')}
        <path transform="translate(${15+axis(x)*2.7},0)" d="M-6 9H6L0 23Z" fill="currentColor"/></svg>`+
        grid(box('甲 '+['{20}','(10,20)','(10,20]'][mode],1),box('乙 '+(record?'更新 ':'插入 ')+x,locks(x)?3:2)),
        `锁住 ${+(mode!==0)} 个间隙和 ${+(mode!==1)} 条记录。乙${locks(x)?'需等待甲释放锁':'不受这把锁阻挡'}。`];
    });
  });

  window.TransformerLabs.register('my-cycle', root => {
    mount(root,'两个事务分别要独占库存 1 和 2，按甲乙交替申请，持锁至结束。停在检测前或模拟选择乙为牺牲者，实际选择由引擎决定。',[
      ['乙顺序',['先 2 后 1','先 1 后 2']],['观察点',['首次申请后','尝试第二把','检测并处理后']]
    ],(same,t)=>{
      const cycle=!same&&t===1, resolved=!same&&t===2, both=!!t&&!cycle;
      const arrow=(left,y)=>`<path d="M${left?175:25} ${y}h${left?-150:150}m${left?8:-8} -6l${left?-8:8} 6l${left?8:-8} 6" fill="none" stroke="currentColor" stroke-width="2"/>`;
      return [grid(box('甲持有 '+(both?'1、2':'1'),1),box(resolved?'乙回滚':same?'乙未获锁':'乙持有 2',resolved?3:1))+
        `<svg aria-hidden="true" width="100%" height="52" viewBox="0 0 200 52">${cycle?arrow(false,12):''}${cycle||same?arrow(true,36):''}</svg>`+
        note('箭头从等待者指向持有者。'+(cycle?'甲等 2，乙等 1。':same?'乙在第一把锁就等甲。':'双方无等待。')),
        `等待边 ${cycle?2:same?1:0} 条。${cycle?'形成环，触发死锁处理。':resolved?'乙释放 2，甲继续，乙应重试整个事务。':same?'统一顺序后只有单向等待。':'各持一把，尚未成环。'}`];
    });
  });
})();
