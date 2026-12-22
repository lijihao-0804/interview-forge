(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  const bar = (label,n,max,start=0) => '<div class="mq-bar"><span>'+label+'</span><div><i style="margin-left:'+100*start/max+'%;width:'+100*n/max+'%"></i></div><b>'+n+'</b></div>';
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-commit"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-outbox', root => {
    lab(root,[['方案',['提交后直接发送','同事务待发表']],['断电点',['写订单后','本地提交后','代理收件后','发布完成后']]],'第一处断点在本地提交前。直接发送没有补扫；待发表恢复时重发所有未标成功的记录。恢复后无故障，不做代理去重。',(m,t)=>{
      const paid=t>0, pending=m&&paid&&t<3, copies=+(t>=2)+ +pending;
      return [lane('断电时',[tag(paid?'订单已提交':'订单回滚',paid),tag(!m||!paid?'无待发项':pending?'待发':'已标记',pending?2:0)])+
        path(tag('代理已有 '+ +(t>=2)),tag('补发 '+ +pending),tag('共 '+copies+' 份',copies===+paid?1:2)),
        !paid?'事务回滚，应重新核对渠道收款。':!copies?'订单已记账，事件丢失。':copies===2?'收件与标记之间仍会重复，下游需要幂等。':'已记账并交付一份事件。'];
    });
  });

  window.TransformerLabs.register('mq-lease', root => {
    lab(root,[['甲到达秒数',1,12,9],['回写',['核验令牌','不核验']]],'甲在 0 秒发出，到达即回写。租约 5 秒，第 5 秒先检查，未完成则乙接管并在第 6 秒送达。同秒到达按甲先展示。代理不去重，只统计甲的旧令牌写入。',(t,m)=>{
      const takeover=t>=5;
      return [bar('甲在途',t,12)+bar('租约',5,12)+(takeover?bar('乙在途',1,12,5):row(tag('乙无需接管')))+
        lane('到达顺序',(takeover?(t>6?['乙','甲']:['甲','乙']):['甲']).map((who,i)=>tag('E17 · '+who,i?2:1))),
        `代理收到 ${1+ +takeover} 份，过期写入 ${+(takeover&&m)} 次。${takeover?'令牌只能约束数据库回写，无法撤回已发出的请求。':'甲在租约内完成。'}`];
    });
  });

  window.TransformerLabs.register('mq-half', root => {
    lab(root,[['结果可查秒数',1,20,11],['本地结果',['提交','回滚']],['未知时',['继续等待','误判为回滚']]],'半消息已存，二次确认丢失。教学设定只在第 5、10、15 秒回查，超过观察窗口只报告待核查，不推断产品最终处置。',(t,m,bad)=>{
      let status='未决';
      const steps=[];
      for(const s of [5,10,15]){
        if(status!=='未决')break;
        status=s>=t?(m?'回滚':'提交'):bad?'回滚':'未决';
        steps.push(tag(s+' 秒 '+status,status==='未决'?2:1));
      }
      return [path(tag('半消息'),...steps),`回查 ${steps.length} 次，可见消息 ${+(status==='提交')} 条。${status==='未决'?'仍需核查本地事务凭证。':!m&&status==='回滚'?'错误回滚令已提交业务失去事件。':'最终决定与本地结果一致。'}`];
    });
  });

  window.TransformerLabs.register('mq-domain', root => {
    lab(root,[['布局',['甲甲乙','甲乙丙','甲甲甲']],['离线',['甲','乙','丙']]],'RabbitMQ 三成员仲裁队列，故障前健康，余下节点互通且能完成选举。只判断多数派，不估计选举时长。',(p,f)=>{
      const places=[[0,0,1],[0,1,2],[0,0,0]][p], n=places.filter(x=>x!==f).length;
      return [list(3,i=>lane('甲乙丙'[i]+'机房',[tag(i===f?'断开':'在线',i===f?2:1),...places.flatMap((x,j)=>x===i?[tag('副本'+(j+1),i!==f)]:[])])).join(''),
        `存活 ${n}/3，需要 2 票。${n>=2?'可形成多数派。':'无法继续多数派写入，不能由此断定数据已丢。'}`];
    });
  });
})();
