(() => {
  'use strict';

  // Images and diagrams above the case may finish after the initial fragment jump.
  const article = document.querySelector('.reader-body');
  const heading = document.getElementById('case-417');
  if (article && heading && location.hash === '#case-417') {
    const align = () => heading.scrollIntoView({behavior:'instant', block:'start'});
    const observer = new ResizeObserver(align);
    const signal = new AbortController();
    const stop = () => {
      observer.disconnect();
      signal.abort();
      clearTimeout(timer);
    };
    const timer = setTimeout(stop, 60000);
    for (const type of ['pointerdown','wheel','touchstart','keydown','hashchange','pagehide']) {
      window.addEventListener(type, stop, {passive:true, signal:signal.signal});
    }
    observer.observe(article);
    align();
  }

  function exercise(root, controls, render) {
    const values = controls.map(c => c.start);
    const options = controls.map(({ name, min, max, choices, start }, i) => choices
      ? `<div class="cs-choice" role="group" aria-label="${name}"><strong>${name}</strong><div>${
          choices.map((x,j)=>`<button type="button" data-i="${i}" data-v="${j}">${x}</button>`).join('')
        }</div></div>`
      : `<label class="cs-range">${name}<output></output><input type="range" aria-label="${name}" data-i="${i}" min="${min}" max="${max}" value="${start}"></label>`);
    root.innerHTML = `<div class="cs-settings">${options.join('')}</div>
      <div class="cs-stage"></div><div class="tl-result" role="status"></div>`;
    const buttons = root.querySelectorAll('button');
    const sliders = root.querySelectorAll('input');
    function update() {
      buttons.forEach(b=>b.setAttribute('aria-pressed', String(values[b.dataset.i] === +b.dataset.v)));
      sliders.forEach(s=>{
        const c = controls[s.dataset.i];
        const caption = c.format(+s.value);
        s.previousElementSibling.value = caption;
        s.setAttribute('aria-valuetext', caption);
      });
      const [chart, result] = render(...values);
      root.querySelector('.cs-stage').innerHTML = chart;
      root.querySelector('.tl-result').textContent = result;
    }
    sliders.forEach(s=>s.oninput = () => { values[s.dataset.i] = +s.value; update(); });
    buttons.forEach(b=>b.onclick = () => { values[b.dataset.i] = +b.dataset.v; update(); });
    update();
  }

  const range = (name,min,max,start,unit=' ms')=>({name,min,max,start,format:x=>x+unit});
  const group = (name,choices,start=0)=>({name,choices,start});
  const grid = (...tiles)=>`<div class="cs-grid">${tiles.join('')}</div>`;
  const card = (title, value, color='')=>`<div class="cs-card ${color}"><small>${title}</small><b>${value}</b></div>`;
  function track(label, max, segments, value) {
    return `<div class="cs-track"><span>${label}</span><div>${
      segments.filter(([a,b])=>b>a).map(([a,b,tone='cs-blue'])=>
        `<i class="${tone}" style="left:${100*a/max}%;width:${100*(b-a)/max}%"></i>`).join('')
    }</div><b>${value}</b></div>`;
  }
  const axis = max=>`<div class="cs-track cs-axis"><span>时间</span><div><span>0</span><span>${max/2}</span><span>${max} ms</span></div><b>时长</b></div>`;

  window.TransformerLabs.register('os-case', root => {
    exercise(root, [range('后台并行度',1,4,4,' 核'),range('请求就绪',25,96,40),
      group('先处理后台工作',['仅运行 25 ms','先做满 100 核毫秒'])], (n,wake,fixed)=>{
      const spent = fixed ? 100 : 25*n;
      const end = Math.ceil(spent/n);
      const start = spent===100 ? 100 : wake;
      const result = start+4, queued=Math.max(0,end-wake), throttle=start-wake-queued;
      return [
        '<p class="cs-caption">单周期配额 100 核毫秒。为隔离变量，规定后台阶段结束后再执行前台请求。每毫秒结算一次用量。</p>'+
        grid(card('后台用量', spent+' 核毫秒'),card('本周期剩余',100-spent+' 核毫秒'),
          card('请求完成',result+' ms',result>100?'cs-red':'cs-green')) +
        axis(104)+track('后台工作',104,[[0,end]],end+' ms')+
        track('等待后台',104,[[wake,end,'cs-gray']],queued+' ms')+
        track('配额耗尽',104,[[Math.max(wake,end),start,'cs-red']],throttle+' ms')+
        track('请求执行',104,[[start,result,'cs-green']],'4 ms'),
        fixed ? `后台完成量相同。等后台结束 ${queued} ms，再等配额 ${throttle} ms。降低并行度只改变了等待原因，请求仍在 104 ms 完成。` :
          spent===100 ? `并行 ${n} 核只持续了 25 ms，却用完了 100 核毫秒配额。把并行度调到 3，再切换后台工作量。` :
          `当前请求可以立即执行，但后台只完成了原来 ${spent}% 的计算量。试着保持后台工作量相同再比较。`
      ];
    });
  });

  window.TransformerLabs.register('jc-case', root => {
    exercise(root,[range('发出取消',94,116,100),group('写入前检查',['检查取消信号','不检查'],1)],(at,guard)=>{
      // This case fixes all race outcomes explicitly. At equal times cancellation comes first.
      const skipped = !guard && at<=104, accepted = at<=114;
      return [
        '<p class="cs-caption">104 ms 发出写入，110 ms 提交，114 ms 交回结果。同一毫秒先处理取消，已发出的写入继续执行。</p>'+
        grid(card('调用方',accepted?'已取消':'已有结果','cs-blue'),card('工作线程',skipped?'停止写入':'已发出'),
          card('最终记账',skipped?'0 次':'1 次',skipped?'cs-green':accepted?'cs-red':'cs-green'))+
        track('取消时点',24,[[at-94,at-93,'cs-red']],at+' ms')+
        track('数据库',24,skipped?[]:[[10,16]],skipped?'未写入':'110 ms')+
        '<p class="cs-caption">横轴从 94 ms 到 118 ms。蓝段为提交前的数据库工作。</p>',
        skipped?'工作线程在发出写入前检查了取消信号。在这个固定顺序下，数据库没有接到请求。':
          !accepted?'结果已经交回，取消请求未被接受。':
          at<=104?'取消已经被接受，工作线程却没有检查它。即使取消得很早，写入仍会发生。':
          '数据库已经收到写入。即使 Future 接受了取消，仍要核对实际业务结果。'
      ];
    });
  });

  window.TransformerLabs.register('vm-case', root => {
    exercise(root,[range('窗口起点',0,120,40),range('观察长度',10,100,60)],(a,len)=>{
      const b=a+len, max= Math.max(150,b);
      const spans = [[12,18],[75,80],[76,79],[115,143]];
      const clipped=spans.map(([l,h])=>[Math.max(a,l),Math.min(b,h)]).filter(([l,h])=>h>l);
      let right=a,sum=0,union=0;
      for(const [l,h] of clipped) {
        sum+=h-l;
        union+=Math.max(0,h-Math.max(l,right));
        right=Math.max(right,h);
      }
      return [
        axis(max)+track('观察窗',max,[[a,b]],len+' ms')+
        track('GC 暂停',max,[[12,18],[76,79],[115,143]],'37 ms')+
        track('安全点',max,[[75,80,'cs-red']],'5 ms')+
        track('实际重叠',max,clipped.map(([l,h])=>[l,h,'cs-green']),union+' ms')+
        grid(card('直接相加',sum+' ms'),card('重复部分',(sum-union)+' ms','cs-red'),card('实际重叠',union+' ms','cs-green')),
        `从 ${a} 到 ${b} ms，停顿与观察窗重合 ${union} ms。${sum>union?'重新标记暂停已经包含在安全点里。':'本窗口内没有重复计时。'}重合时长不代表优化后一定能节省这么多。`
      ];
    });
  });

  window.TransformerLabs.register('my-case', root => {
    exercise(root,[range('执行进度',0,4,3,' / 4'),group('冲突后的决定',['回滚整个重试','提交剩余操作'])],(step,commit)=>{
      const own = step===2 || step===3 || (step===4 && commit);
      const stock = step===0?2:own?0:1, reserved=step===0?4:5;
      const gap = 6-stock-reserved;
      const before = step===2||step===3;
      const units=Array.from({length:6},(_,i)=>i<reserved?'cs-blue':i<reserved+stock?'cs-green':'cs-red');
      return [
        `<p class="cs-caption">${['原始样本','第一次购买已提交','重试又扣掉一件库存','重试插入时唯一键冲突',commit?'重试线程误提交':'重试已回滚'][step]}</p>`+
        `<div class="cs-stock">${units.map(t=>`<b class="${t}">${t==='cs-blue'?'占用':t==='cs-green'?'可售':'缺口'}</b>`).join('')}</div>`+
        grid(card('订单占用',reserved+' 件'),card('可售库存',stock+' 件'),card('缺口',gap+' 件',gap?'cs-red':'cs-green')),
        `6 − ${stock} − ${reserved} = ${gap}。${before?
          '这里显示重试事务自己的视角。另一会话的新普通读仍看到可售 1 件。':
          gap?'只留下 1 张新订单，却少了 2 件库存。唯一键没有撤销之前的扣减。':
          step===4?'回滚恢复了重试前的库存，第一次购买仍然有效。':'账目守恒。将执行进度推进到最后一步，比较两种决定。'}`
      ];
    });
  });

  window.TransformerLabs.register('dist-case', root => {
    exercise(root,[group('顾客',['417','418']),group('请求号',['R417','新号']),group('报价',['Q8 · 129 元','Q9 · 139 元'],1)],
      (person,key,quote)=>{
        const same = !person && !key;
        return [
          '<p class="cs-caption">原收据属于用户 417，使用 R417 和 Q8，订单为 941701。假设两份报价都在有效期内，新购买均已确认。</p>'+
          grid(card('身份检索',same?'命中原记录':'无旧记录',same?'cs-blue':''),
            card('购买内容',!same?'首次登记':quote?'发生改变':'完全相同',same&&quote?'cs-red':''),
            card('处理',!same?'新建':quote?'拒绝':'重放',same&&quote?'cs-red':'cs-green')),
          !same?`新的身份组合可以登记一笔 ${quote?139:129} 元购买。新请求号应当由新的购买意图产生。`:
            quote?'同一请求号试图改变已成交的报价，应当报冲突。不得再扣款或改价。':
            '返回原订单 941701 和成交价 129 元。没有再次扣减库存。'
        ];
      });
  });

  window.TransformerLabs.register('mq-case', root => {
    const records = [[830,'E17','A'],[830,'E17','A'],[831,'E17','A'],[832,'E92','A'],[833,'E93','B']];
    exercise(root,[group('去重依据',['消费位置','事件号','订单号','包裹任务'],1),range('已送达',1,5,5,' / 5')], (kind,n)=>{
      const seen = new Set(), counts={A:0,B:0};
      const rows = records.slice(0,n).map(([offset,event,parcel],i)=>{
        const key = [offset,event,941701,'941701-'+parcel+'-1'][kind];
        const duplicate = seen.has(key);
        seen.add(key);
        if(!duplicate) counts[parcel]++;
        const bad = !duplicate ? counts[parcel]>1 : counts[parcel]===0;
        return `<div class="cs-delivery"><small>${i+1}</small><span>${offset}</span><span>${event}</span>
          <span>${parcel}</span><b class="${bad?'cs-red':duplicate?'':'cs-green'}">${duplicate?bad?'漏建':'跳过':bad?'多建':'建单'}</b></div>`;
      });
      return [
        '<div class="cs-delivery"><small>次</small><span>位置</span><span>事件</span><span>包裹</span><span>结果</span></div>'+rows.join('')+
        grid(card('包裹 A',counts.A+' 份',counts.A===1?'cs-green':'cs-red'),card('包裹 B',counts.B+' 份',n<5?'':counts.B?'cs-green':'cs-red')),
        counts.A>1?'同一包裹 A 出现了多份任务，消费位置和事件号都可能变化。':
          n===5&&!counts.B?'订单号太粗。包裹 B 属于同一订单，却也要独立拣货。':
          n===5?'两个包裹各建单一次。撤销重建时由业务明确提升任务版本。':'当前每个已送达的包裹恰有一份任务。继续投递，检查这个条件能否保持。'
      ];
    });
  });

  window.TransformerLabs.register('math-case', root => {
    const rows = [[411,2,0],[412,5,0],[413,8,1],[414,11,0],[415,12,0],[417,18,1],[418,35,0],[419,75,1]];
    exercise(root,[range('分数严格大于',0,80,10,'%'),range('每笔漏放损失',5,150,90,' 元')], (t,loss)=>{
      let cost=0, correct=0, selected=0;
      const chart = rows.map(([id,p,risk])=>{
        const send=p>t, pay=send?(risk?3:10):(risk?loss:0);
        selected+=Number(send);correct+=Number(+send===risk);cost+=pay;
        return `<div class="cs-pred"><span>R${id}</span><div><b class="${risk?'cs-red':'cs-blue'}" style="width:${p}%"></b><i style="left:${t}%"></i></div><span>${p}%</span><strong>${send?'送审':'放行'}</strong></div>`;
      }).join('');
      return [
        '<p class="cs-caption">竖线标出阈值。条长是预测概率，橙色条代表事后确认的风险订单，蓝色条代表正常订单。</p>'+chart+
        grid(card('送审',selected+' 笔'),card('准确率',100*correct/8+'%'),card('实际成本',cost+' 元','cs-blue')),
        `若预测概率可靠，按费用表推得阈值为 ${(1000/(loss+7)).toFixed(1)}%。这里的支出按八个已知标签计算，样本中的最低点不一定能推广。`
      ];
    });
  });

  window.TransformerLabs.register('infra-case', root => {
    const arrivals = [0,1,2,3,14,15,16,40];
    exercise(root,[range('最大批量',1,8,4,' 条'),range('额外等待',0,12,3)], (limit,wait)=>{
      let i=0,free=0,busy=0;
      const batches=[],latencies=[];
      while(i<arrivals.length){
        const start=Math.max(free,Math.min(arrivals[i]+wait,arrivals[i+limit-1]??Infinity));
        let j=i+1;
        while(j<arrivals.length && j-i<limit && arrivals[j]<=start)j++;
        const duration=4+2*(j-i);
        free=start+duration;
        busy+=duration;
        batches.push(j-i);
        for(let k=i;k<j;k++)latencies.push({start,end:free,time:free-arrivals[k]});
        i=j;
      }
      const late=latencies.filter(x=>x.time>14).length;
      const max=Math.max(60,free);
      return [
        '<p class="cs-caption">灰段表示排队，彩色段表示同批执行。超过 14 ms 的请求标橙。每批耗时为 4 ms 加每条 2 ms。</p>'+
        axis(max)+latencies.map(({start,end,time},k)=>track('ABCDEFGH'[k],max,
          [[arrivals[k],start,'cs-gray'],[start,end,time>14?'cs-red':'cs-green']],time+' ms')).join('')+
        grid(card('忙碌',busy+' ms'),card('最后完成',free+' ms'),card('超时',late+' 笔',late?'cs-red':'cs-green')),
        `每批请求数依次为 ${batches.join('、')}。${8-late} 笔在预算内完成。${limit===4&&wait>=3?'试着在 3 ms 与 10 ms 之间切换，比较设备忙碌时间与超时数。':'队列中等了多久，也算进每笔请求的延迟。'}`
      ];
    });
  });
})();
