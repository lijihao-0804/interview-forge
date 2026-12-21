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
    root.innerHTML = `<div class="jc-pool"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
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

  window.TransformerLabs.register('jc-admit', root => {
    lab(root,[['核心数',1,4,2],['额外线程上限',0,4,2],['队列容量',1,6,3],['队列',['有界','无界','直接交接']],['突发任务',1,16,7]],(c,e,k,type,n)=>{
      const cap=[k,n,0][type],base=Math.min(c,n),queued=Math.min(cap,n-base),extra=Math.min(e,n-base-queued),reject=n-base-queued-extra
      return [`<div class="jc-flow">${[base,queued,extra,reject].map((count,i)=>count?`<span style="flex:${count}">${'①②③④'[i]}</span>`:'').join('')}</div>`+lane('① 核心首任务',slots(c,base))+lane('② 队列',cap?slots(type===1?queued:cap,queued,i=>c+i+1):'无缓冲')+
        lane('③ 扩容首任务',slots(e,extra,i=>c+queued+i+1))+lane('④ 拒绝',slots(reject,reject,i=>n-reject+i+1)),
        `线程 ${base+extra}/${c+e}，排队 ${queued}，拒绝 ${reject}。${type===1?'队列始终接纳，最大线程数未发挥作用。':`第 ${c+cap+1} 个任务开始${e?'扩容':'被拒绝'}。`}`,
        '运行中的空池，无任务完成，无空闲接收者，创建线程总能成功。数字为提交序号，拒绝后继续提交。']
    })
  });

  window.TransformerLabs.register('jc-reject', root => {
    lab(root,[['拒绝策略',['抛出异常','调用者运行','静默丢弃','丢最旧再试']],['任务耗时（毫秒）',10,100,40],['池状态',['运行','已关闭接纳']]],(p,d,closed)=>{
      const caller=p===1&&!closed,replace=p===3&&!closed
      return [lane('忙碌线程',box(1)+box(2))+lane('先进先出',replace?chain(4,5,6):chain(3,4,5))+
        lane('第六项去向',box(p===0?'拒绝并抛异常':caller?'提交线程':replace?'队尾':'静默丢弃',caller||replace))+
        bar('调用者占用',caller?d:0,100),
        `调用者额外执行 ${caller?d:0} 毫秒。${caller?'六项均有执行路径，提交线程被拖慢。':replace?'任务 3 被移除，任务 6 排到末尾。':p===0?'任务 6 未执行，异常交给调用方。':'任务 6 未执行且无异常。'}`,
        '两线程、三槽队列均满，使用 execute，拒绝期间无其他竞争。已关闭指已调用 shutdown，原队列继续处理。']
    })
  });

  window.TransformerLabs.register('jc-shutdown', root => {
    lab(root,[['宽限期（秒）',0,9,4],['运行任务',['响应中断','忽略中断']]],(t,ignore)=>{
      const done=Math.min(6,2*Math.floor(t/3)),active=done===6?0:2,left=6-done-active
      return [seq(2,j=>lane(`线程 ${j+1}`,seq(3,i=>box(`${2*i+j+1} · ${i*3+3<=t?'完成':i*3<=t?ignore?'继续':'中断退出':'退回'}`,i*3<=t&&t<i*3+3))))+bar('等待秒数',t,9),
        `完成 ${done}，退回 ${left}，中断退出 ${ignore?0:active}，仍执行 ${ignore?active:0}。${ignore&&active?'发出中断后池仍未终止。':'工作线程可退出。'}`,
        '两线程处理六项，每项三秒。先停止接纳，超时再立即关闭。边界时刻先完成并启动下一项，响应者立即退出。']
    })
  });

  window.TransformerLabs.register('jc-local', root => {
    lab(root,[['甲结束时',['忘记清理','最终清理']],['乙调度到',['线程一','线程二']],['乙进入时',['直接读取','先设置乙']]],(clear,j,set)=>{
      const a=clear?'空':'甲',b=set?'乙':j?'空':a
      return [lane('甲执行后',box('一 · '+a)+box('二 · 空'))+lane('乙读取时',box('一 · '+(j?a:b),!j)+box('二 · '+(j?b:'空'),j)),
        `乙读到「${b}」，错误身份 ${+(b==='甲')} 个。${!clear&&j?'本次没串用，线程一仍残留甲。':'在任务的最终清理块中移除上下文。'}`,
        '线程池两条长寿命线程，共用一个静态线程局部变量，初始值为空，两个请求依次执行。']
    })
  });

  window.TransformerLabs.register('jc-retain', root => {
    lab(root,[['工作线程',1,12,6],['每份大小（兆字节）',1,16,4],['阶段',['键仍存活','弱键已回收','后续扫描已清除','提前主动移除']]],(n,m,s)=>{
      const size=s<2?n*m:0
      return [lane('强引用',s<2?chain('线程','映射表','条目',m+' 兆字节的值'):chain('线程','映射表'))+
        lane('弱引用',s<2?box(s?'条目 ⇢ 空':'条目 ⇢ 键',s):'无条目')+bar('保留总量',size,n*16),
        `仍可达的值合计 ${size} 兆字节，其中失效条目保留 ${s===1?size:0}。回收弱键本身不会断开值的强引用。`,
        '每线程一个独立值，均无其他引用。扫描假设确实触及该条目，主动移除发生在丢失键之前，未计对象开销。']
    })
  });
})();
