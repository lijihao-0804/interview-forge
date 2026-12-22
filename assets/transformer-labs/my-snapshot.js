(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-snapshot-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-snapshot-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const bar = (name, n, max, state=1) => `<div>${name} · <b>${n}</b><div class="my-snapshot-track"><div class="my-snapshot-b${state}" style="width:${100*n/Math.max(1,max)}%"></div></div></div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-snapshot">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-snapshot-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-snapshot-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-transfer', root => {
    mount(root,'买家 100 元，商家 20 元，无手续费。故障指连接中断，未提交部分回滚，成功提交按可靠持久化处理。旁观者只读已提交值。',[
      ['付款（元）',1,100,40],['边界',['单事务','逐句自动提交']],['断点',['扣款后断线','入账后断线','正常完成']]
    ],(v,auto,t)=>{
      const debit=auto||t===2, credit=t===2||auto&&t===1, a=100-(debit?v:0), b=20+(credit?v:0);
      const ledger=(label,x,y)=>grid(box(label),box(x+' 元',1),box(y+' 元',2));
      return [grid(box('阶段'),box('买家'),box('商家'))+ledger('初始',100,20)+ledger('扣后本端',100-v,20)+
        ledger('扣后旁观',auto?100-v:100,20)+(t?ledger('入账本端',100-v,20+v):'')+ledger('最终',a,b),
        `最终 ${a+b} 元，差额 ${120-a-b} 元。${a+b!==120?'扣款已经提交，断线不能撤销它。':debit?'两笔均已持久化。':'未提交修改一起撤销。'}`];
    });
  });

  window.TransformerLabs.register('my-stock', root => {
    mount(root,'初始 5 件，甲乙先普通读到 5，随后依次写并提交。覆盖方案都写入预先算好的常量，条件方案只在影响一行时接单。',[
      ['每单件数',1,5,3],['写法',['写回旧值减数量','当前库存足够才减']]
    ],(n,safe)=>{
      const first=5-n, ok=!safe||first>=n, end=safe&&ok?first-n:first, sold=n*(1+Number(ok));
      return [box(safe?`UPDATE stock SET qty=qty-${n} WHERE id=1 AND qty>=${n}`:`UPDATE stock SET qty=${first} WHERE id=1`)+
        grid(box('甲读 5'),box('乙读 5'))+grid(box('甲写 '+first,1),box(ok?'乙写 '+end:'乙未命中',ok?1:3))+
        bar('已售',sold,10)+bar('账面剩余',end,10,2),
        `接单 ${1+Number(ok)} 笔，已售加剩余为 ${sold+end} 件。${safe?'满足库存守恒。':'丢失一次扣减，超卖 '+Math.max(0,sold-5)+' 件。'}`];
    });
  });

  window.TransformerLabs.register('my-isolation', root => {
    mount(root,'显式事务甲普通读同一主键，乙尝试把 5 改成 2。串行化下甲持共享锁，乙等待到甲结束。读未提交展示一种可能结果。',[
      ['甲隔离级别',['读未提交','读已提交','可重复读','串行化']],['乙意图',['提交','回滚']]
    ],(level,abort)=>{
      const wait=level===3, mid=level?5:2, last=abort||level>=2?5:2;
      return [grid(box('甲 ↓'),box('乙 ↓'))+
        [['读 5','尚未写'],['读 '+mid,wait?'等待排他锁':'已写 2，未提交'],['读 '+last,wait?'仍等待':abort?'已回滚':'已提交'],['结束',wait?'获锁后'+(abort?'回滚':'提交'):'已结束']].map(([a,b],i)=>grid(box(a,i===1&&!level?3:1),box(b,wait&&i===1?3:0))).join(''),
        `甲读到 5 → ${mid} → ${last}。${!level?'第二次脏读。':last!==5?'同一行出现不可重复读。':wait?'乙无法在甲事务中途修改。':'未读到变化。'}最终库存 ${abort?5:2}。`];
    });
  });

  window.TransformerLabs.register('my-phantom', root => {
    mount(root,'RR 显式事务。甲查主键 10 至 30，原有 10、30。乙在两次读之间插入 20 并尝试提交，甲不写。加锁读用 FOR UPDATE。',[
      ['首次',['快照读','加锁读']],['再次',['加锁读','快照读']]
    ],(lock,snap)=>{
      const more=!lock&&!snap;
      return [note('甲首次')+strip([10,'空隙',30],(_,i)=>i===1?lock?3:0:1)+
        box(lock?'乙插入 20 等待间隙释放':'乙插入 20 并提交',lock?3:2)+note('甲再次')+
        strip([10,more?20:'空隙',30],(_,i)=>i===1?more?2:0:1),
        `行数 2 → ${more?3:2}。${lock?'首次范围锁阻止插入。':snap?'复用快照，20 不可见。':'当前读看到已提交的 20，混用两种读不共享同一视图。'}`];
    });
  });

  window.TransformerLabs.register('my-view', root => {
    mount(root,'创建者 8，下一待分配号 12。其他活跃读写事务为 6 和可选的 10，其余较早编号均已提交。各编号代表独立候选版本。',[
      ['版本事务号',4,13,10],['事务10在建视图时',['活跃','已提交']]
    ],(id,done)=>{
      const reason=x=>x===8?'自己写入':x<6?'早于活跃下界':x>=12?'达到或超过上界':x===6||x===10&&!done?'在活跃集合中':'区间内已提交';
      const visible=x=>x===8||x<12&&x!==6&&(x!==10||done===1);
      return [note('活跃集合 '+(done?'{6}':'{6, 10}')+' ｜ ✓ 可见，× 不可见')+
        [4,9].map(k=>grid(...seq(5,j=>{const x=j+k; return box(x+(visible(x)?'✓':'×')+(x===id?' ↑':''),x===id?visible(x)?2:3:0);}))).join('')+
        box('事务 '+id+' → '+reason(id),visible(id)?2:3),
        `版本 ${id} ${visible(id)?'可见，读取该版本':'不可见，沿回滚指针继续找'}。视图建立后的提交不会改变这份名单。`];
    });
  });

  window.TransformerLabs.register('my-chain', root => {
    mount(root,'甲先开始。事务 4、7、11 依次提交同一行，库存从 9 到 6 再到 2。甲第二次普通读在全部提交后，无自身写入。',[
      ['首次普通读',['4 提交后、7 开始前','7 提交后、11 开始前','11 提交后']],['隔离级别',['可重复读','读已提交']]
    ],(t,rc)=>{
      const target=rc?2:t, qty=[9,6,2];
      return [note('第二次读 · 从当前记录向旧版本回溯')+
        [2,1,0].map(i=>box(`事务 ${[4,7,11][i]} ｜ 库存 ${qty[i]} ${i>target?'↓ 追溯 undo':i===target?'✓ 取用':'未访问'}`,i>target?3:i===target?2:0)).join(''),
        `首次 ${qty[t]} 件，再读 ${qty[target]} 件，追溯 ${2-target} 跳。${rc?'每次普通读重建视图。':'复用首次普通读的视图，起点并非 BEGIN。'}`];
    });
  });
})();
