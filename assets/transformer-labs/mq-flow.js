(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  const bar = (label,n,max,start=0) => '<div class="mq-bar"><span>'+label+'</span><div><i style="margin-left:'+100*start/max+'%;width:'+100*n/max+'%"></i></div><b>'+n+'</b></div>';
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-flow"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
      '<label>'+label+' '+(Array.isArray(a)
        ? '<select>'+a.map((x,i)=>'<option value="'+i+'">'+x+'</option>').join('')+'</select>'
        : '<b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">')+'</label>'
    ).join('')+Object.keys(actions).map(x=>'<button type="button">'+x+'</button>').join('')+
      '</div><div class="mq-view"></div><div class="tl-result" aria-live="polite"></div><div class="tl-note">'+note+'</div></div>';
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el=>{
        if(el.type==='range') el.previousElementSibling.textContent=el.value;
        return Number(el.value);
      }));
      root.querySelector('.mq-view').innerHTML=view;
      root.querySelector('.tl-result').textContent=result;
    }
    controls.forEach(el=>el.addEventListener('input', update));
    root.querySelectorAll('button').forEach((el,i)=>el.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('mq-handoff', root => {
    let sent=false, points=false, sms=false, tried=false;
    lab(root,[],'订单与待发事件已一起落库。假设代理为两个订阅各留一份任务，每个按钮只完成一次交接。',()=>[
      path(tag('收款 P7',1),tag('待发 E17',1),tag(sent?'代理已收':'代理等待',sent))+
      lane('↳ 积分',[tag(points?'入账 99':sent?'待入账':'未收到',points)])+
      lane('↳ 通知',[tag(sms?'已送达':sent?'待发送':'未收到',sms)]),
      tried&&!sent?'代理还没有事件，先发布 E17。':`已完成 ${+points + +sms}/2 个订阅，当前可用 ${points?99:0} 积分。`
    ],{'发布事件':()=>sent=true,'积分入账':()=>{tried=true;points=sent},'发送通知':()=>{tried=true;sms=sent}});
  });

  window.TransformerLabs.register('mq-critical', root => {
    lab(root,[['短信毫秒',10,400,200],['排队毫秒',0,500,60]],'库存 20、优惠券 15、积分 50、日志 30、待发写入 3，单位毫秒。并发无争用，异步三项同时出队。',(s,q)=>{
      const serial=115+s, parallel=35+Math.max(s,50), end=38+q+50, max=Math.max(serial,end);
      return [bar('串行返回',serial,max)+bar('并发返回',parallel,max)+bar('异步返回',38,max)+bar('等待出队',q,max,38)+bar('积分执行',50,max,38+q),
        `异步少等 ${serial-38} 毫秒，但积分在第 ${end} 毫秒才可用，串行到账在第 ${85+s} 毫秒。`];
    });
  });

  window.TransformerLabs.register('mq-peak', root => {
    lab(root,[['峰值秒数',1,6,3],['谷底秒数',1,12,4]],'初始为空，峰期每秒到达 150 条，谷期 30 条，持续处理 70 条。每柱表示一秒末的库存。',(p,v)=>{
      const high=p*80,left=Math.max(0,high-v*40);
      return ['峰期 → 谷期（虚线分隔）<div class="mq-wave">'+list(p+v,i=>`<span style="height:${100*Math.max(0,i<p?(i+1)*80:high-(i-p+1)*40)/high}%;${i===p?'border-left:2px dashed var(--text)':''}"></span>`).join('')+'</div>',
        `最高积压 ${high} 条，至少需要 ${2*p} 秒谷期。下一轮带入 ${left} 条。`];
    });
  });

  window.TransformerLabs.register('mq-groups', root => {
    lab(root,[['分区数',1,8,5],['积分人数',1,7,3]],'Kafka 普通消费组，两个组都订阅整个主题。组内按分区号轮转分配，每区有 10 条待读。',(p,c)=>{
      const group=(name,n)=>list(n,i=>{
        const part=list(p,j=>j).filter(j=>j%n===i);
        return lane(name+(i+1),part.length?part.map(j=>tag('区'+j,1)):[tag('空闲',2)]);
      }).join('');
      return [lane('日志',list(p,j=>tag('区'+j)))+
        '<div class="mq-fork"><div>↓ 积分组'+group('积分',c)+'</div><div>↓ 审计组'+group('审计',2)+'</div></div>',
        `积分组最多 ${Math.min(p,c)} 人并行，空闲 ${Math.max(0,c-p)} 人。两组合计读取 ${20*p} 条次。`];
    });
  });

  window.TransformerLabs.register('mq-delivery', root => {
    lab(root,[['策略',['先确认','先入账','先入账并去重']],['崩溃时点',['第一步后','第一步前','两步后']]],'单条消息已交给消费者。只崩溃一次，未确认必重投，恢复后成功；去重与入账在同一事务。',(m,t)=>{
      const k=[1,0,2][t], ack=k>(m?1:0), done=k>(m?0:1), n=+done+ +!ack, count=m===2?Math.min(n,1):n;
      return [lane('首次', (m?['入账','确认']:['确认','入账']).map((x,i)=>tag(x+(i<k?' ✓':' 未做'),i<k)))+
        path(tag('重启'),tag(ack?'无重投':'再次投递',!ack),tag(count*99+' 分',count===1?1:2)),
        `投递 ${ack?1:2} 次，入账 ${count} 次。${count===0?'提前确认留下漏发窗口。':count===2?'至少一次投递可能多发。':n>count?'业务唯一键拦下重复。':'这次断点没有造成差额。'}`];
    });
  });
})();
