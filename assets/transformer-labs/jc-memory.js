(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i)).join('');
  const box = (label, active=false) => `<span class="jc-cell${active?' jc-on':''}">${label}</span>`;
  const lane = (label, content) => `<div class="jc-line"><b>${label}</b><div>${content || '—'}</div></div>`;
  const chain = (...items) => items.map(v => box(v)).join(' → ');
  const bar = (name, value, max, offset=0) => lane(name, `<div class="jc-track"><div style="margin-left:${100*offset/max}%;width:${100*value/max}%"></div></div><strong>${value}</strong>`);

  // 保留控件焦点。选择项传序号，动作按钮只改变本次挂载的局部状态。
  function lab(root, fields, draw, actions={}) {
    root.innerHTML = `<div class="jc-memory"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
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

  window.TransformerLabs.register('jc-states', root => {
    const names=['新建','可运行','阻塞','等待','限时等待','终止']
    let s=0, trace=[0]
    const go=i=>()=>{s=i;trace.push(i)}
    lab(root,[],()=>[
      lane('六态',names.map((n,i)=>box(n,i===s)).join(''))+lane('最近路径',chain(...trace.slice(-6).map(i=>names[i]))),
      `已转换 ${trace.length-1} 次。${['只能启动一次','就绪和执行中都算可运行','等待进入被占用的同步块','无期限挂起，等待许可','睡眠中，等待超时','执行结束，不能再次启动'][s]}。`,
      '恢复分别模拟成功取得监视器、收到许可或睡眠到期。忽略意外唤醒。',
      [s!==0,s!==1,s!==1,s!==1,s<2||s>4,s!==1]
    ],{'启动':go(1),'争锁失败':go(2),'挂起':go(3),'睡眠':go(4),'恢复':go(1),'执行完毕':go(5)})
  });

  window.TransformerLabs.register('jc-interrupt', root => {
    lab(root,[['中断时',['睡眠中','已挂起（park）','计算中']],['异常处理',['吞掉异常','重新设置中断']],['末尾检查',['只查询','查询并清除']]],(p,r,c)=>{
      const flag=Number(!!(p||r))
      return [lane('收到中断',chain('置位 1',p?p===1?'挂起返回':'继续计算':'抛异常并清零'))+
        lane('检查前',box('标志 '+flag,flag))+lane('检查后',box('标志 '+(c?0:flag),flag&&!c)),
        `检查返回 ${flag}，抛出异常 ${p?0:1} 次。${p?'此路径不进入异常处理。':r?'上层检查能看到取消请求。':'取消信号在捕获处丢失。'}`,
        '只有一次中断，1 表示已置位，0 表示未置位。当前线程调用 interrupted() 会清除标志，isInterrupted() 只查询。']
    })
  });

  window.TransformerLabs.register('jc-publish', root => {
    lab(root,[['标志',['普通变量','易失变量']],['甲的顺序',['先写数据','先发信号']],['乙读到',['就绪','未就绪']]],(v,o,r)=>{
      const edge=v&&!r, safe=edge&&!o
      return [`<div class="jc-bridge">${box(o?'发布标志':'写 42')} → ${box(o?'写 42':'发布标志')}
            <span style="grid-column:${o?1:3}">${edge?'↓':'×'}</span>
            <span style="grid-column:${o?1:3}">${box(r?'读假':'读真',edge)}</span>
            <span style="grid-column:${o?1:3}">↓ 读数据</span></div>`+lane('标志写 → 读',box(edge?'↓ 同步边成立':'× 无此同步边',edge))+
        lane('允许值',box(42,true)+(safe?'':box(0))),
        `有 ${safe?1:2} 种候选值。${safe?'程序顺序与标志同步边相接，数据写先行发生于读。':'数据写到读之间没有完整保证，不能排除 0。'}`,
        '数据初值 0，标志初值假，各写一次。乙无条件读取普通数据，无其他同步。']
    })
  });

  window.TransformerLabs.register('jc-orders', root => {
    lab(root,[['两个变量',['普通','均为易失变量']],['甲读乙的值',0,1,0],['乙读甲的值',0,1,0]],(v,a,b)=>{
      let count=0
      const paths=['甲甲乙乙','甲乙甲乙','甲乙乙甲','乙乙甲甲','乙甲乙甲','乙甲甲乙']
      const graph=paths.map(s=>{
        const x=+(s.lastIndexOf('甲')>s.indexOf('乙')), y=+(s.lastIndexOf('乙')>s.indexOf('甲'))
        const hit=x===a&&y===b
        count+=+hit
        return lane(`${x}，${y}`,box([...s].map((t,i)=>t+(s.indexOf(t)===i?'写':'读')).join(' → '),hit))
      }).join('')
      return [lane('内存模型',box(v?'易失访问':'普通访问')+' → '+box((count||!v)?'允许所选结果':'排除所选结果',count||!v))+graph,`顺序一致交错中有 ${count}/6 条匹配。${count?'该结果可出现。':v?'易失访问受同步顺序约束，双零不可能。':'普通变量有数据竞争，内存模型仍允许双零。'}`,
        '两变量初值均为 0，各线程先写自己的变量为 1，再读对方。左列依次为甲、乙读数。路径数量不代表概率。']
    })
  });

  window.TransformerLabs.register('jc-increment', root => {
    let value=0,pc=[0,0],local=[0,0]
    const step=i=>()=>{
      if(pc[i]===0)local[i]=value
      else if(pc[i]===1)local[i]++
      else value=local[i]
      pc[i]++
    }
    lab(root,[],()=>{
      const n=pc.filter(x=>x===3).length
      return [seq(2,i=>lane('甲乙'[i]+' · 局部 '+(pc[i]?local[i]:'—'),['读','加一','写回'].map((t,j)=>box(t,j<pc[i])).join(' → ')))+
        bar('易失计数',value,2)+bar('原子对照',n,2),
        `完成 ${n} 次，丢失 ${n-value} 次。${n>value?'后写覆盖了同一个结果。':'读和写分别可见，整个自增仍可被穿插。'}`,
        '易失变量的自增拆成读、加一、写回。高亮表示已执行。对照组每次完成时做一次原子加一。重置后让甲先走完三步再试。',pc.map(x=>x===3)]
    },{'甲走一步':step(0),'乙走一步':step(1)})
  });
})();
