(() => {
  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const cell = (label, tone = 0, size = 1) =>
    '<span class="net-reliability-cell" data-tone="' + tone + '" style="flex:' + size + ' 1 0%">' + label + '</span>';
  const strip = parts => '<div class="net-reliability-strip">' + parts + '</div>';
  const row = (label, parts) => '<div class="net-reliability-row"><div>' + label + '</div>' + strip(parts) + '</div>';
  const bar = (label, value, max, tone = 1) => row(label,
    (value ? cell('', tone, value) : '') + (max > value ? cell('', 0, max - value) : ''));

  // Range definitions contain min, max, initial value and optional step.
  // A string array supplies discrete options. A function supplies a local action.
  function mount(root, fields, draw, note) {
    const controls = document.createElement('div');
    controls.className = 'tl-controls net-reliability-controls';
    const plot = document.createElement('div');
    plot.className = 'net-reliability-plot';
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

  window.TransformerLabs.register('net-deadline', root => {
    mount(root,{'总预算 s':[5,40,30],'Runtime 耗时 s':[1,25,10],'数据库耗时 s':[1,15,6]},(budget,rag,db)=>{
      let elapsed=1, fail='';
      const rows=['网关','Runtime','RAG','数据库','返回'].map((name,i)=>{
        const left=Math.max(0,budget-elapsed);
        if(i===4&&fail) return '';
        const label=name+' · '+(fail?'未到达':`余 ${left}s`);
        const line=bar(label,left,budget,left?1:3);
        if(i<4&&!fail){
          const cost=[4,rag,10,db][i];
          elapsed+=cost;
          if(elapsed>budget||(elapsed===budget&&i<3)) fail=name;
        }
        return line;
      });
      return [rows.join(''),fail?`在 ${fail} 耗尽预算，客户端最多等待 ${budget} 秒。`:`共 ${elapsed} 秒，剩 ${budget-elapsed} 秒。`];
    },'到网关前用 1 秒，网关用 4 秒，Runtime 处理后进入 RAG，RAG 再用 10 秒。横条表示进入各层时剩余时间，忽略回程。');
  });

  window.TransformerLabs.register('net-retry', root => {
    mount(root,{'策略':['指数退避','Full Jitter'],'截止时间 s':[1,8,8]},(jitter,limit)=>{
      const sample=[[8,15,31],[3,18,27],[6,9,38]];
      const counts=new Map();
      const lines=sample.map((delays,i)=>{
        let t=0;
        const labels=[];
        const dots=(jitter?delays:[10,20,40]).map(d=>{
          t+=d;
          const skip=t>=limit*10;
          if(!skip) counts.set(t,(counts.get(t)||0)+1);
          labels.push((skip?'×':'')+t/10);
          return `<i style="left:${t*1.25}%;background:var(--${skip?'muted':'brand'})"></i>`;
        });
        return `客户端 ${'ABC'[i]} · ${labels.join(' / ')} s<div class="net-reliability-time"><b style="width:${limit*12.5}%"></b>${dots.join('')}</div>`;
      });
      return [lines.join(''),`同一时刻最多 ${Math.max(0,...counts.values())} 次重试，共 ${[...counts.values()].reduce((a,b)=>a+b,0)} 次。`];
    },'只读请求在 0 秒首次失败，每次立即失败，最多重试三次。使用上表示例间隔的累加值。横轴 0～8 秒，底色为预算，× 和灰点为取消。');
  });

  window.TransformerLabs.register('net-bucket', root => {
    let tokens=10, outcome='初始满桶', passed=0, denied=0;
    mount(root,{'本批请求':[1,15,10],'提交一批':n=>{
      passed=Math.min(n,tokens);
      denied=n-passed;
      tokens-=passed;
      outcome=`放行 ${passed}，拒绝 ${denied}`;
    },'经过 1 秒':()=>{
      const gain=Math.min(5,10-tokens);
      tokens+=gain;
      outcome=`补入 ${gain}，溢出 ${5-gain}`;
    }},n=>[row('桶内令牌',list(10,i=>cell(i<tokens?'●':'·',i<tokens?1:0)))+
      row('下一批预估',list(n,i=>cell(i<tokens?'✓':'×',i<tokens?2:3)))+
      (passed+denied?row('上次提交',list(passed+denied,i=>cell(i<passed?'✓':'×',i<passed?2:3))):''),
      `${outcome}。剩余 ${tokens}/10 个令牌。`],
    '容量 10，每秒补 5 个，时间只由按钮推进。每个请求扣 1 个，✓ 放行，× 直接拒绝。');
  });

})();
