(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  const bar = (label,n,max,start=0) => '<div class="mq-bar"><span>'+label+'</span><div><i style="margin-left:'+100*start/max+'%;width:'+100*n/max+'%"></i></div><b>'+n+'</b></div>';
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-broker"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-route', root => {
    const keys=['order.paid.cn','order.paid.cn.app','order.paid','refund.paid.cn','order','refund'];
    lab(root,[['路由键',keys]],'主题交换机按点分词。星号恰好吃一个词，井号可吃零到多个词。每条绑定连接不同队列。',i=>{
      const words=keys[i].split('.');
      const match=([p,...ps],ws)=>!p?!ws.length:p==='#'?list(ws.length+1,j=>match(ps,ws.slice(j))).some(Boolean):
        !!ws.length&&(p==='*'||p===ws[0])&&match(ps,ws.slice(1));
      let n=0;
      const routes=['order.paid.*','order.#','*.paid.cn'].map((p,j)=>{
        const ok=match(p.split('.'),words);
        n+=+ok;
        return path(tag(p),tag(['积分','审计','境内提醒'][j]+(ok?' ✓':' ×'),ok?1:2));
      });
      return [lane('来信',words.map(w=>tag(w,1)))+routes.join(''),`命中 ${n}/3 个队列。${n&&!match(['order','paid','*'],words)?'路由成功，却没有送到积分队列。':!n?'没有匹配的绑定。':'检查每个目标的绑定条件。'}`];
    });
  });

  window.TransformerLabs.register('mq-replay', root => {
    lab(root,[['上线日',1,8,5],['保留天数',1,7,3]],'每天一批，日末加入。Kafka 普通日志和 RocketMQ 普通消息假定按整批保留，新组显式从最早可用位置读。RabbitMQ 普通队列当天才创建并在当日发布后绑定，无归档。',(d,r)=>{
      const n=Math.min(d,r);
      return [['Kafka','RabbitMQ','RocketMQ'].map((x,j)=>lane(x,list(d,i=>tag((i+1)+'日'+(j!==1&&i>=d-n?' ✓':' ×'),j!==1&&i>=d-n)))).join(''),
        `两种保留日志各能补 ${n} 批，仍缺 ${d-n} 批。新绑定的队列收到 0 批历史消息。`];
    });
  });

  window.TransformerLabs.register('mq-timer', root => {
    lab(root,[['支付落库分钟',25,45,32],['投递迟到分钟',0,12,4]],'RocketMQ 定时消息示例。30 分钟到期，允许实际关单前支付。同刻支付先提交，状态更新原子互斥。仅模拟本地状态。',(p,l)=>{
      const t=30+l, paid=p<=t;
      return [bar('到期',30,45)+bar('支付尝试',p,45)+bar('收到提醒',t,45)+
        path(tag(paid?'已支付':'待支付'),tag('条件关单'),tag(paid?'跳过':'关闭',1)),
        `第 ${t} 分钟条件更新 ${+!paid} 行。${paid?'直接覆盖会误关已支付订单。':'后到的支付不能直接入账，需核对渠道并补偿。'}`];
    });
  });

  window.TransformerLabs.register('mq-returns', root => {
    lab(root,[['绑定',['仅审计','无绑定','积分与审计']],['强制路由',['开启','关闭']]],'RabbitMQ 已存在的交换机，启用发布确认，无备用交换机，代理正常且回执不丢。只模拟这两个目标。',(b,m)=>{
      const ret=b===1&&!m;
      return [path(tag('发布'),tag('交换机'),tag(['审计','无目标','积分、审计'][b],b===2?1:2))+
        lane('回执',[...(ret?[tag('先退回',2)]:[]),tag('肯定确认',1)]),
        `入队 ${[1,0,2][b]} 份，退回 ${+ret} 次。${b===1&&m?'消息被丢弃。':'肯定确认不能单独证明积分队列收到了消息。'}`];
    });
  });

  window.TransformerLabs.register('mq-prefetch', root => {
    let ready=[1,2,3,4,5], flying=[],done=[],blocked=false;
    lab(root,[],'RabbitMQ 单消费者，手动逐条确认，预取上限为 2。断线后未确认任务重新入队，图中按编号排列，不承诺实际重投顺序。',()=>{
      const strip=(name,xs,s)=>lane(name,xs.length?xs.map(x=>tag('件'+x,s)):[tag('空')]);
      return [strip('就绪',ready,0)+strip('在途',flying,2)+strip('已确认',done,1),
        `可再取 ${Math.min(ready.length,2-flying.length)} 件，断线会重排 ${flying.length} 件。${blocked?'已达预取上限，先确认。':''}`];
    },{'取一件':()=>{blocked=flying.length===2;if(!blocked&&ready.length) flying.push(ready.shift())},
      '确认首件':()=>{blocked=false;if(flying.length)done.push(flying.shift())},
      '断开并重连':()=>{blocked=false;ready=ready.concat(flying).sort((a,b)=>a-b);flying=[]}});
  });
})();
