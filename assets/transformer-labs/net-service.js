(() => {
  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const cell = (label, tone = 0, size = 1) =>
    '<span class="net-service-cell" data-tone="' + tone + '" style="flex:' + size + ' 1 0%">' + label + '</span>';
  const strip = parts => '<div class="net-service-strip">' + parts + '</div>';
  const row = (label, parts) => '<div class="net-service-row"><div>' + label + '</div>' + strip(parts) + '</div>';
  const bar = (label, value, max, tone = 1) => row(label,
    (value ? cell('', tone, value) : '') + (max > value ? cell('', 0, max - value) : ''));

  // Range definitions contain min, max, initial value and optional step.
  // A string array supplies discrete options. A function supplies a local action.
  function mount(root, fields, draw, note) {
    const controls = document.createElement('div');
    controls.className = 'tl-controls net-service-controls';
    const plot = document.createElement('div');
    plot.className = 'net-service-plot';
    const result = document.createElement('div');
    result.className = 'tl-result';
    result.setAttribute('aria-live', 'polite');
    const hint = document.createElement('div');
    hint.className = 'tl-note';
    hint.textContent = note;
    const values = [];
    function update() {
      const [graphic, summary] = draw(...values);
      plot.innerHTML = graphic;
      result.textContent = summary;
    }
    for (const [name, spec] of Object.entries(fields)) {
      if (typeof spec === 'function') {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = name;
        button.onclick = () => { spec(...values); update(); };
        controls.append(button);
        continue;
      }
      const range = typeof spec[0] === 'number';
      const label = document.createElement('label');
      const input = document.createElement(range ? 'input' : 'select');
      const readout = document.createElement('span');
      readout.className = 'tl-num';
      label.append(name, readout, input);
      if (range) {
        Object.assign(input, { type: 'range', min: spec[0], max: spec[1], step: spec[3] || 1, value: spec[2] });
      } else {
        spec.forEach((item, i) => input.add(new Option(item, i)));
      }
      const index = values.length;
      function read() {
        values[index] = Number(input.value);
        if (range) readout.textContent = ' ' + input.value;
      }
      read();
      input.oninput = () => { read(); update(); };
      controls.append(label);
    }
    root.append(controls, plot, result, hint);
    update();
  }

  window.TransformerLabs.register('net-epoll', root => {
    mount(root,{'每次读取 B':[100,1000,400,100],'等待轮数':[1,5,2],'处理方式':['只读一次','循环读到 EAGAIN']},(n,rounds,drain)=>{
      const left=[];
      const graph=['LT','ET'].map((mode,k)=>{
        let bytes=1000;
        const rows=list(rounds,i=>{
          const ready=bytes>0&&(!k||!i);
          if(ready) bytes=drain?0:Math.max(0,bytes-n);
          return bar(`${i+1} · ${ready?'可读':'无事件'} · 余 ${bytes} B`,bytes,1000,ready?1:3);
        });
        left.push(bytes);
        return mode+rows;
      });
      return [graph.join(''),`LT 剩 ${left[0]} B，ET 剩 ${left[1]} B。`+(left[1]&&!drain?'ET 下继续非阻塞读取，避免遗留数据。':'已读空或本轮已排空。')];
    },'起始到达 1000 B，之后无新数据、关闭或其他事件。每轮一次 epoll_wait，条长为处理后的积压量。');
  });

  window.TransformerLabs.register('net-pool', root => {
    mount(root,{'池大小':[1,6,2],'Pool 超时 ms':[50,550,250,100]},(n,limit)=>{
      let failed=0;
      const rows=list(6,i=>{
        const wait=Math.floor(i/n)*100;
        const timeout=wait>limit;
        if(timeout) failed++;
        const start=Math.min(limit,wait), run=timeout?0:100;
        return row(`#${i+1} · ${timeout?'超时':'连接 '+(1+i%n)}`,
          (start?cell('',timeout?3:1,start):'')+(run?cell('',2,run):'')+(start+run<600?cell('',0,600-start-run):''));
      });
      return [rows,`${6-failed} 个完成，${failed} 个等待超时。最后完成于 ${Math.ceil((6-failed)/n)*100} ms。`];
    },'6 个请求同时到达，按编号排队，已建连接每次独占 100 ms。横轴 0～600 ms，蓝等候、绿执行、橙等到超时。');
  });

  window.TransformerLabs.register('net-balance', root => {
    mount(root,{'策略':['轮询','加权轮询','最少连接'],'新增请求':[1,20,10],'A 已有连接':[0,15,8]},(mode,n,a)=>{
      const active=[a,3,2], added=[0,0,0];
      const sequence=list(n,i=>{
        const k=mode===0?i%3:mode===1?Number('0000011122'[i%10]):active.indexOf(Math.min(...active));
        active[k]++;
        added[k]++;
        return cell('ABC'[k],k+1);
      });
      return ['按到达顺序分派<div class="net-service-order">'+sequence+'</div>'+
        list(3,i=>row(`${'ABC'[i]} · ${active[i]}（+${added[i]}）`,
          list(35,j=>cell('',j<active[i]-added[i]?1:j<active[i]?2:0)))),
        `新增 A/B/C = ${added.join(' / ')}。`+(mode===2?'每次重新比较当前活跃数。':'分配顺序不受现有连接数影响。')];
    },'B、C 初始各 3、2 条，每请求新增一条且暂不释放。加权按 5∶3∶2 成组轮转，平局按字母顺序。下图蓝为已有、绿为新增。');
  });

  window.TransformerLabs.register('net-queue', root => {
    mount(root,{'持续流入 /s':[0,300,0,25],'消费能力 /s':[50,300,100,25],'第几秒':[0,15,5]},(rate,capacity,t)=>{
      const backlog=i=>Math.max(0,1000+(rate-capacity)*i);
      const max=backlog(15)>1000?backlog(15):1000;
      return ['积压量 · 0～15 秒<div class="net-service-bars">'+list(16,i=>
        '<div style="height:'+100*backlog(i)/max+'%;background:var(--'+(i===t?'warning':'brand')+')" title="'+backlog(i)+'"></div>')+'</div>'+
        bar('积压 '+backlog(t),backlog(t),max,3),
        `已消费 ${1000+rate*t-backlog(t)} 条。`+(rate<capacity?`第 ${Math.ceil(1000/(capacity-rate))} 秒末清空。`:rate===capacity?'只能抵消新增流量。':'持续积压，队列无法消除过载。')];
    },'初始突发 1000 条，随后每秒先入队再消费，容量无限。橙柱标记所选秒末，纵轴按峰值缩放。');
  });

})();
