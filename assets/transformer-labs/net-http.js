(() => {
  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const cell = (label, tone = 0, size = 1) =>
    '<span class="net-http-cell" data-tone="' + tone + '" style="flex:' + size + ' 1 0%">' + label + '</span>';
  const strip = parts => '<div class="net-http-strip">' + parts + '</div>';
  const row = (label, parts) => '<div class="net-http-row"><div>' + label + '</div>' + strip(parts) + '</div>';
  const bar = (label, value, max, tone = 1) => row(label,
    (value ? cell('', tone, value) : '') + (max > value ? cell('', 0, max - value) : ''));

  // Range definitions contain min, max, initial value and optional step.
  // A string array supplies discrete options. A function supplies a local action.
  function mount(root, fields, draw, note) {
    const controls = document.createElement('div');
    controls.className = 'tl-controls net-http-controls';
    const plot = document.createElement('div');
    plot.className = 'net-http-plot';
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

  window.TransformerLabs.register('net-cache', root => {
    mount(root,{'缓存年龄 s':[0,7200,3500,100],'源站':['仍为 v1','已改为 v2'],'原响应策略':['max-age=3600','no-cache','no-store']},(age,v,p)=>{
      const local=!p&&age<3600;
      const full=!local&&(v||p===2);
      return [bar('年龄 '+age+' s',age,7200,local?2:3)+
        strip(cell('浏览器',1)+cell(local?'无请求':p===2?'GET →':'带 ETag →',local?0:1)+cell('源站 v'+(v+1)))+
        strip(cell('使用 v'+(full?v+1:1),2)+cell(local?'本地复用':full?'← 200':'← 304',2))+
        bar('响应体 '+(full?100:0)+' KB',full?100:0,100,1),
        local?'缓存仍新鲜，即使源站更新也不询问。':full?'下载完整响应体。':'验证器匹配，304 不带资源正文。'];
    },'上次获取 v1，带 ETag，资源大小固定 100 KB。no-store 时没有本地副本，年龄无效。忽略头部流量。');
  });

  window.TransformerLabs.register('net-streams', root => {
    const frames=['A1','B1','A2','B2','A3','B3'];
    mount(root,{'缺失位置':frames,'阶段':['等待重传','已补齐']},(lost,fixed)=>{
      const counts=[];
      const lines=['HTTP/2 · TCP','HTTP/3 · QUIC'].map((name,quic)=>{
        let delivered=0;
        const blocks=list(6,i=>{
          const ok=fixed||i<lost||(quic&&(i%2!==lost%2));
          if(ok) delivered++;
          return cell(frames[i]+'<br>'+(ok?'✓':i===lost?'×':'等'),ok?2:i===lost?3:1);
        });
        counts.push(delivered);
        return name+strip(blocks);
      });
      return [lines.join(''),`已交付数据块数 · HTTP/2 为 ${counts[0]}，HTTP/3 为 ${counts[1]}。`];
    },'A、B 为独立流，每包一块，按图示次序发送。× 为丢失，等为已到但受阻。忽略头部依赖、共享拥塞和应用缓冲。');
  });

  window.TransformerLabs.register('net-dns', root => {
    mount(root,{'记录年龄 s':[0,600,300,10],'委派缓存':['无','已知 .com','已知权威服务器']},(age,level)=>{
      const hit=age<300;
      const stages=['根 → .com','.com → 权威','权威 → A 记录'];
      const queries=hit?0:3-level;
      return [bar('剩余 TTL',Math.max(0,300-age),300,2)+
        strip(cell('客户端 →',1)+cell('递归解析器',1))+
        list(3,i=>row('第 '+(i+1)+' 层',cell(stages[i]+(hit||i<level?' · 跳过':' · 查询'),hit||i<level?0:1)))+
        strip(cell('← 203.0.113.'+(hit?20:21),2)),
        `${hit?'沿用缓存，剩 '+(300-age)+' 秒':'缓存到期，重新获取'}。递归解析器向外查询 ${queries} 次。`];
    },'api.example.com 的旧 A 记录 TTL 为 300 秒，缓存后源站立即换至 .21。假定客户端无缓存，委派含可用地址，每层一次往返。');
  });

})();
