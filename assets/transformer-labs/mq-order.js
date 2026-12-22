(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  const bar = (label,n,max,start=0) => '<div class="mq-bar"><span>'+label+'</span><div><i style="margin-left:'+100*start/max+'%;width:'+100*n/max+'%"></i></div><b>'+n+'</b></div>';
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-order"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-rehash', root => {
    lab(root,[['新分区数',3,8,4]],'固定八个键，散列值取 3 至 10，用散列值对分区数取余。历史记录不迁移，新旧分区独立消费。',p=>{
      let n=0;
      const lines=list(8,i=>{
        const h=i+3,a=h%3,b=h%p;
        n+=+(a!==b);
        return path(tag('键'+h),tag('旧区'+a),tag('新区'+b+(a!==b?' 迁':' 留'),a!==b?2:1));
      });
      return ['<div class="mq-map">'+lines.join('')+'</div>',`${n}/8 个键跨区。${n?'新事件可能先完成，切换前需交接进度或按版本校验。':'这个样本无需跨区交接。'}`];
    });
  });

  window.TransformerLabs.register('mq-finish', root => {
    lab(root,[['付款耗时',1,12,8],['策略',['并发覆盖','同键串行','并发按版本更新']]],'付款快照版本 2 在第 0 秒开始，发货快照版本 3 在第 1 秒就绪，处理需 3 秒。同刻完成先写付款。',(p,m)=>{
      const start=m===1?p:1, t=start+3, stale=p>t;
      return [bar('付款',p,15)+bar('发货',3,15,start)+path(tag('已创建'),...((stale?['已发货',m===2?'拒绝旧版':'已付款']:['已付款','已发货']).map(x=>tag(x,1)))),
        `全部结束用时 ${Math.max(p,t)} 秒，最终版本 ${stale&&!m?2:3}。${stale&&!m?'晚完成的付款覆盖了发货。':'新快照得以保留。'}`];
    });
  });

  window.TransformerLabs.register('mq-gap', root => {
    lab(root,[['到达顺序',['仅 3','3 → 2','2 → 3']],['数据形式',['完整快照','增量只看版本','增量等齐前缀']]],'起点版本 1 有 10 分。版本 2 加 20，版本 3 减 5，对应完整快照为 30 和 25。',(o,m)=>{
      let v=1,b=10,wait=false;
      const steps=[[3],[3,2],[2,3]][o].map(x=>{
        if(m===2&&x>v+1)wait=true;
        else if(x>v){
          v=x;b=m?b+(x===2?20:-5):x===2?30:25;
          if(wait){b-=5;v=3;wait=false}
        }
        return tag('收'+x+' · '+b+'分'+(wait?' 暂存':''),wait?2:1);
      });
      return [path(tag('10 分'),...steps),`本地版本 ${v}，余额 ${b}。${wait?'等版本 2 补齐再应用 3。':b!==25?'跳过增量导致少了 20 分。':'已还原完整结果。'}`];
    });
  });

  window.TransformerLabs.register('mq-race', root => {
    lab(root,[['乙查询时机',['甲提交前','甲提交后']],['保护',['只查再写','凭证唯一约束']]],'同一笔 P7，读已提交，甲先写且成功。唯一冲突时乙回滚整笔事务，流水与余额一起提交。',(late,u)=>{
      const twice=!late&&!u;
      return [lane('甲',[tag('① 查空'),tag((late?'②':'③')+' 提交 +99',1)])+
        lane('乙',[tag(late?'③ 查到':'② 查空'),tag(late?'结束':u?'④ 插入冲突':'④ 提交 +99',twice?2:1)]),
        `生成 ${twice?2:1} 笔流水，余额 ${twice?198:99} 分。${late?'当前时序未触发竞争，试试提前查询。':u?'唯一索引裁决了并发写入。':'两次查询都没看到对方的写入。'}`];
    });
  });

  window.TransformerLabs.register('mq-marker', root => {
    lab(root,[['方案',['先写缓存标记','数据库同事务','缓存加数据库唯一键']],['断电',['写标记后、入账前','入账提交后']],['重投分钟',1,20,5]],'缓存标记有效 10 分钟，缓存命中即跳过。数据库同事务方案断电前未提交则一起回滚。仅一次重投。',(m,d,t)=>{
      const block=m!==1&&t<10,hit=m!==0&&d, n=d+ +(!block&&!hit);
      return [path(tag(d?'已入账':'未入账'),tag(block?'缓存拦截':hit?'唯一键拦截':'重投入账',1),tag(99*n+' 分',n===1?1:2)),
        `${n} 笔流水。${!n?'缓存把尚未完成的工作挡掉了。':n>1?'标记过期后失去保护。':'本次只有一笔生效。'}`];
    });
  });
})();
