(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-kafka"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-acks', root => {
    lab(root,[['同步副本数',1,3,3],['最小同步数',1,3,2],['确认方式',['全部同步副本','仅首领']],['已追上跟随者数',0,2,1]],'固定三副本，同步集合含首领且请求期间不变。跟随者数按同步集合内人数截断。仅看追加和确认，忽略超时与刷盘。',(n,min,m,k)=>{
      const denied=!m&&n<min, copies=denied?0:1+Math.min(k,n-1), ack=!denied&&(m||copies===n);
      return [lane('副本',list(3,i=>tag(['首领','跟随甲','跟随乙'][i]+(i>=n?' 集合外':i<copies?' 已写':' 未写'),i<copies?1:2))),
        `追加 ${copies} 份。${denied?'同步数不足，写入前拒绝。':ack?'可以确认。'+(copies===1?'此刻只有一份。':''):`仍需 ${n-copies} 个同步副本追上，最小同步数只是准入门槛。`}`];
    });
  });

  window.TransformerLabs.register('mq-water', root => {
    lab(root,[['慢副本末端',100,110,107],['事务',['103 起未决','已提交']],['读取',['只读已提交','允许未提交']]],'右界均不包含。首领与快副本末端 110，同步集合固定，假定复制进度已反馈，水位已更新。仅画数据位置，忽略控制记录和空洞。',(hw,tx,m)=>{
      const lso=tx?hw:Math.min(103,hw), end=m?hw:lso;
      const ruler=(name,end)=>'<div>'+name+' · 右界 '+end+'</div><div class="mq-ruler">'+
        list(10,i=>'<span class="mq-slot'+(i+100<end?' mq-filled':'')+'">'+(i+100)+'</span>').join('')+'</div>';
      return [ruler('首领日志',110)+ruler('高水位',hw)+ruler('稳定区',lso)+
        lane('位置',list(10,i=>tag(i+100+(i+100<end?' 可读':i+100<hw?' 等事务':' 等复制'),i+100<end?1:2))),
        `高水位 ${hw}，稳定边界 ${lso}。从 100 能读 ${end-100} 条，另有 ${110-end} 条暂不可读。`];
    });
  });

  window.TransformerLabs.register('mq-prefix', root => {
    const done=new Set();
    lab(root,[],'只看一个分区，连续取回 41 至 45。点击代表该项持久化完成，重复点击无效。始终提交第一条未完成的位置。',()=>{
      let c=41;
      while(done.has(c)) c++;
      return [row(...list(5,i=>tag((41+i)+(done.has(i+41)?' ✓':' 待办'),i+41<c?1:done.has(i+41)?2:0))),
        `可提交 ${c}，此时崩溃会再读 ${46-c} 条，其中 ${done.size-(c-41)} 条已完成。`];
    },Object.fromEntries(list(5,i=>['完成 '+(41+i),()=>done.add(i+41)])));
  });

  window.TransformerLabs.register('mq-rebalance', root => {
    lab(root,[['轮询间隔秒数',1,12,8],['撤销前',['未提交','已提交完成前缀']]],'动态成员，教学设定超过 5 秒即完成重新分配，旧代提交被拒。区 2 原提交 41，甲已完成 41、42；独立外部写入不受组代次保护。',(t,s)=>{
      const moved=t>5, start=s?43:41;
      return [path(tag('甲 · 第7代'),tag(moved?'区2 → 乙 · 第8代':'区2 仍属甲',1))+
        lane('甲提交43',[tag(moved?'代次失效':'提交成功',moved?2:1)])+
        lane('已处理', [41,42].map(x=>tag(x+(moved&&!s?' 重读':' 不重读'),moved&&!s?2:1))),
        moved?`乙从 ${start} 开始，重读 ${43-start} 条已处理消息。旧提交不能覆盖新进度。`:'甲仍持有分区，提交后恢复位置为 43。'];
    });
  });

  window.TransformerLabs.register('mq-finale', root => {
    lab(root,[['唯一键',['事件号','收款凭证','不去重']],['客服动作',['生成 E18','只查证据']]],'同一商户、每笔收款一次基础奖励。甲处理 41 后未提交进度，乙重读 41；补发时 42 携带新事件号。每笔增加 99 分。',(m,s)=>{
      const seen=new Set();
      const ledger=(s?[17,17]:[17,17,18]).map((e,i)=>{
        const key=m===0?e:m===1?7:i, hit=seen.has(key);
        seen.add(key);
        return path(tag(['甲 41','乙 41','乙 42'][i]),tag('E'+e+' / P7'),tag(hit?'拦截':'+99',hit?2:1));
      });
      return [ledger.join(''),`处理 ${ledger.length} 次，流水 ${seen.size} 笔，余额 ${99*seen.size} 分，多发 ${99*(seen.size-1)} 分。${!m&&!s?'事件号挡住了重读，却挡不住新事件。':''}`];
    });
  });
})();
