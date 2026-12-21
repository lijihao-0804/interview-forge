(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-safety"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-timeout', root => {
    lab(root,[['超时后',['不重发','普通重发','同序号幂等重发']]],'首发可能丢在去程或回程。重发必达；幂等模型限 Kafka 同一生产者会话、分区及有效序号窗口。',m=>{
      const a=+!!m,b=1+ +(m===1);
      return [path(tag('请求丢失'),tag('超时'),tag(a+' 条',a?1:2))+path(tag('回执丢失'),tag('超时'),tag(b+' 条',b===1?1:2)),
        `代理共保存 ${a}～${b} 条。${m===2?'换新业务请求重新发送仍可能重复。':'仅凭超时无法区分两条历史。'}`];
    });
  });

  window.TransformerLabs.register('mq-offset', root => {
    lab(root,[['已顺序入账条数',0,6,2],['已提交位置',41,47,45]],'Kafka 一批取回 41 至 46，当前读取位置 47。立即崩溃，从提交位置恢复，无去重且无其他记录。',(n,c)=>{
      const end=41+n;
      return [lane('恢复清单',list(6,i=>{
        const x=41+i, done=x<end, skip=x<c;
        return tag(x+(done?skip?' 完成':' 重做':skip?' 漏掉':' 待读'),done===skip?+done:2);
      })),`从 ${c} 接手，漏掉 ${Math.max(c-end,0)} 条，重复入账 ${Math.max(end-c,0)} 条。安全提交点是 ${end}。`];
    });
  });

  window.TransformerLabs.register('mq-retry', root => {
    lab(root,[['恢复秒数',1,25,9],['最多重试',0,6,4]],'首次在第 0 秒。失败后依次等待 1、2、4、8 秒，此后封顶 8 秒。忽略执行耗时与抖动，恢复后必成功。',(t,r)=>{
      const tries=[0];
      while(tries.length<=r&&tries.at(-1)<t) tries.push(tries.at(-1)+Math.min(8,2**(tries.length-1)));
      const last=tries.at(-1), ok=last>=t;
      const ticks=list(31,i=>'<span class="mq-tick'+(i>=t?' mq-open':'')+'">'+(tries.includes(i)?(i>=t?'✓':'×'):'')+'</span>').join('');
      return ['每格一秒，底色从恢复时刻开始<div class="mq-clock">'+ticks+'</div>'+path(...tries.map(x=>tag(x+' 秒'+(x>=t?' ✓':' ×'),x>=t?1:2))),`共尝试 ${tries.length} 次。${ok?`恢复后再等 ${last-t} 秒成功。`:`第 ${last} 秒用尽预算，转入死信队列。`}`];
    });
  });

  window.TransformerLabs.register('mq-dead', root => {
    let fixed=false, attempts=0, duplicate=true, pending=true;
    lab(root,[],'隔离区有格式损坏的 P7 和已发过奖励的 P8。每次扫描全部隔离项，失败仍隔离，按凭证唯一入账。',()=>[
      lane('隔离区',[tag(pending?'P7 '+(fixed?'已修复':'损坏'):'P7 已移出',pending?2:0),tag(duplicate?'P8 待核':'P8 已去重',!duplicate)])+
      lane('流水',[tag('P8 +99',1),...(pending?[]:[tag('P7 +99',1)])]),
      `累计检查 ${attempts} 条次，隔离剩余 ${+pending + +duplicate} 条，余额 ${pending?99:198} 分。`
    ],{'重放隔离项':()=>{attempts+=+pending + +duplicate;duplicate=false;if(fixed)pending=false},'修复 P7':()=>fixed=true});
  });
})();
