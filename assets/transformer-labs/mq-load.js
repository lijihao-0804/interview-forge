(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const sum = xs => xs.reduce((a,b) => a+b,0);
  const row = (...xs) => '<div class="mq-row">'+xs.join('')+'</div>';
  const tag = (label, state=0) => '<span class="mq-cell mq-s'+Number(state)+'">'+label+'</span>';
  const lane = (name, xs) => row('<strong>'+name+'</strong>', ...xs);
  const path = (...xs) => row(...xs.map((x,i) => (i?' → ':'')+x));
  const bar = (label,n,max,start=0) => '<div class="mq-bar"><span>'+label+'</span><div><i style="margin-left:'+100*start/max+'%;width:'+100*n/max+'%"></i></div><b>'+n+'</b></div>';
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = '<div class="mq-load"><div class="tl-controls">'+fields.map(([label,a,b,v]) =>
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

  window.TransformerLabs.register('mq-drain', root => {
    lab(root,[['新增条数',0,900,450],['完成条数',0,900,600]],'起始积压 1200 条，观察一分钟。之后按相同恒定速率连续处理，无重试；以业务完成计数。',(a,b)=>{
      const n=1200+a-b;
      return [bar('起始',1200,2100)+bar('新增',a,2100,1200)+bar('剩余',n,2100),
        `净消化 ${b-a} 条/分钟。${b>a?`从现在起还需约 ${(n/(b-a)).toFixed(2)} 分钟。`:b===a?'积压不变，无法排空。':'积压仍在增加。'}`];
    });
  });

  window.TransformerLabs.register('mq-hot', root => {
    lab(root,[['零号区每秒流入',30,120,80],['每区每秒容量',30,90,50]],'总流入每秒 120 条，余量平分给另外两区，按连续速率计算。一区一人，初始为空。',(a,c)=>{
      const rates=[a,(120-a)/2,(120-a)/2], backlog=rates.map(x=>Math.max(0,x-c)*60);
      return [rates.map((x,i)=>bar('区'+i+' 流入',x,120)+bar('可处理',Math.min(c,x),120)+row(tag('一分钟积压 '+backlog[i],backlog[i]?2:1))).join(''),
        `总容量 ${3*c} 条/秒，一分钟仍积压 ${sum(backlog)} 条，闲置 ${3*c-sum(rates.map(x=>Math.min(x,c)))} 条/秒。`];
    });
  });

  window.TransformerLabs.register('mq-pressure', root => {
    lab(root,[['容量',2,16,8],['满载',['暂停拉取','拉取后丢弃']],['经过秒数',1,10,4]],'每秒上游新增 6 件，本地先取再处理 3 件，初始为空。暂停时仅取空位数；丢弃模式取走全部并确认，故意演示损失。',(cap,m,t)=>{
      let upstream=0,q=0,lost=0,done=0;
      for(let i=0;i<t;i++){
        upstream+=6;
        const take=Math.min(cap-q,upstream);
        q+=take;upstream-=take;
        if(m){lost+=upstream;upstream=0}
        const n=Math.min(q,3);q-=n;done+=n;
      }
      return [path(tag('上游 '+upstream),tag('本地 '+q),tag('完成 '+done,1))+lane('秒末缓冲',list(cap,i=>tag(i<q?'占':'空',i<q))),
        `到达 ${6*t} 件，等待 ${upstream+q} 件，完成 ${done} 件，丢失 ${lost} 件。${m?'低水位可能掩盖丢失。':'暂停拉取保留了上游积压。'}`];
    });
  });

  window.TransformerLabs.register('mq-batch', root => {
    lab(root,[['每批条数',1,100,20],['每秒均匀到达',10,600,200]],'单工作者，凑满才发，固定耗时 10 毫秒，每条 2 毫秒。首条延迟按空系统首批算，持续吞吐按满批无空转算。',(n,r)=>{
      const wait=1000*(n-1)/r, cost=10+2*n, speed=1000*n/cost;
      return [bar('凑批',+wait.toFixed(1),wait+cost+1)+bar('固定',10,wait+cost+1,wait)+bar('逐条',2*n,wait+cost+1,wait+10),
        `首条等到整批完成约 ${(wait+cost).toFixed(1)} 毫秒。上限 ${speed.toFixed(1)} 条/秒，${speed<r?'持续输入会积压。':speed===r?'没有余量。':'容量足够。'}`];
    });
  });
})();
