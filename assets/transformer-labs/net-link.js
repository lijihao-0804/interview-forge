(() => {
  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const cell = (label, tone = 0, size = 1) =>
    '<span class="net-link-cell" data-tone="' + tone + '" style="flex:' + size + ' 1 0%">' + label + '</span>';
  const strip = parts => '<div class="net-link-strip">' + parts + '</div>';
  const row = (label, parts) => '<div class="net-link-row"><div>' + label + '</div>' + strip(parts) + '</div>';
  const bar = (label, value, max, tone = 1) => row(label,
    (value ? cell('', tone, value) : '') + (max > value ? cell('', 0, max - value) : ''));

  // Range definitions contain min, max, initial value and optional step.
  // A string array supplies discrete options. A function supplies a local action.
  function mount(root, fields, draw, note) {
    const controls = document.createElement('div');
    controls.className = 'tl-controls net-link-controls';
    const plot = document.createElement('div');
    plot.className = 'net-link-plot';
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

  window.TransformerLabs.register('net-frame', root => {
    mount(root, {'应用数据 B':[0,1460,1000], '封装到':['以太网','IPv4','TCP','应用层']}, (n,k)=>{
      const pad = Math.max(0,46-n-40);
      const fields = [['MAC',14,1],['IP',20,1],['TCP',20,1],['数据',n,2],['填充',pad,3],['FCS',4,1]];
      const active = fields.filter(([,size],i)=>(size || i===3) && i>=k && (!k || i<=3));
      const total = active.reduce((s,f)=>s+f[1],0);
      return [strip(active.map(([key,size,t])=>cell(key+'<br>'+size,t)).join(''))+
        bar('总长 '+total+' B',total,1518)+bar('有效载荷',n,1518,2),
        '新增 '+(total-n)+' B'+(!k ? '，其中填充 '+pad+' B。以太网数据区至少 46 B。':'，尚未加链路层首尾。')];
    },'无选项、无 VLAN。上排按字段排列，下方按字节比例，帧长不含前导码。');
  });

  window.TransformerLabs.register('net-delay', root => {
    mount(root,{'带宽 Mbps':[1,100,10],'距离 km':[100,3000,1000,100]},(b,d)=>{
      const send=12/b, prop=d/200, total=send+prop;
      const end=total*10, first=prop*10, last=send*10;
      const path=`<svg class="net-link-path" viewBox="0 0 270 86" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 8H270 M0 78H270" stroke="var(--line)" stroke-width="2"/>
        <path d="M0 8H${last} L${end} 78H${first}Z" fill="var(--brand-soft)" stroke="var(--brand)" stroke-width="1.5"/>
        <path d="M0 8H${last}" stroke="var(--warning)" stroke-width="6"/>
        <path d="M${first} 78H${end}" stroke="var(--success)" stroke-width="6"/>
      </svg>`;
      return [`发送端 · 0 ～ ${send.toFixed(2)} ms`+path+
        `接收端 · ${prop.toFixed(2)} ～ ${total.toFixed(2)} ms`,
        `发送 ${send.toFixed(2)} ms ＋ 传播 ${prop.toFixed(2)} ms ＝ ${total.toFixed(2)} ms`];
    },'横轴固定为 0～27 ms。橙为发送，绿为接收，两条斜线跟踪首尾比特。单链路传 1500 B，传播速率 20 万 km/s，忽略排队和处理。');
  });

  window.TransformerLabs.register('net-arp', root => {
    mount(root,{'目的 IP':['192.168.1.20','8.8.8.8'],'ARP 缓存':['未命中','命中']},(far,hit)=>{
      const target=far?'192.168.1.1':'192.168.1.20';
      return [strip(cell('A · .10',1)+cell('B · .20')+cell('网关 · .1'))+
        (hit?'':strip(cell('查询',1)+cell('广播 ↓',3)+cell('广播 ↓',3))+
        strip(cell('收到回复',2)+cell(far?'—':'B → A',far?0:2)+cell(far?'网关 → A':'—',far?2:0)))+
        strip(cell('发送帧',1)+cell(far?'—':'交给 B',far?0:2)+cell(far?'交给网关':'—',far?2:0)),
        `查 ${target} 的 MAC，帧内目的 IP 仍为 ${far?'8.8.8.8':target}。`];
    },'A、B、网关同属 192.168.1.0/24。每列一台设备，从上向下看，缓存命中可跳过广播。');
  });

  window.TransformerLabs.register('net-switch', root => {
    const ports='ABCD';
    const learned=new Set();
    let src=0,dst=1;
    function send(a,b) {
      src=a;
      dst=b;
      learned.add(a);
    }
    send(0,1);
    mount(root,{'A → B':()=>send(0,1),'B → A':()=>send(1,0),'C → B':()=>send(2,1),'清表后 A → B':()=>{ learned.clear(); send(0,1); }},()=>{
      const known=learned.has(dst);
      const wires=list(4,i=>{
        const x=12.5+25*i;
        const color=i===src?'brand':i!==3&&(!known||i===dst)?'success':'line';
        return `<path d="M${x} 1V5L50 18" fill="none" stroke="var(--${color})" stroke-width="3" vector-effect="non-scaling-stroke"/>`;
      });
      const diagram=`<svg class="net-link-path" viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true">${wires}
        <rect x="40" y="15" width="20" height="5" rx="1" fill="var(--brand)"/></svg>`;
      return [strip(list(4,i=>cell(ports[i]+' · '+(i+1))))+
        strip(list(4,i=>i===src?cell('入 ↓',1):i===3?cell('隔离'):!known||i===dst?cell('出 ↑',2):cell('—')))+diagram+
        row('已学 MAC',list(4,i=>cell(learned.has(i)?ports[i]:'—',learned.has(i)?1:0))),
        `学习源 ${ports[src]} → 端口 ${src+1}。目的 ${ports[dst]} `+(known?'已知，只转发到端口 '+(dst+1)+'。':'未知，同 VLAN 内除入端口外泛洪。')];
    },'初始已发送 A → B。前三个端口属于同一 VLAN，D 属于另一 VLAN。');
  });

  window.TransformerLabs.register('net-prefix', root => {
    const nets=['192.168.1.','192.168.2.','10.0.0.'];
    mount(root,{'前三段':nets,'末字节':[0,255,150]},(k,n)=>{
      const bits=(nets[k]+n).split('.').map(v=>Number(v).toString(2).padStart(8,'0')).join('');
      const networks=['192.168.0.0','192.168.1.0','192.168.1.128','0.0.0.0'];
      const lengths=[16,24,25,0];
      const prefix=networks.map((net,i)=>net.split('.').map(v=>Number(v).toString(2).padStart(8,'0')).join('').slice(0,lengths[i]));
      const match=prefix.map(p=>bits.startsWith(p));
      const best=[2,1,0,3].find(i=>match[i]);
      return [nets[k]+n+' · 末字节 '+bits.slice(24)+
        list(4,i=>row(`R${i+1} /${lengths[i]} · ${i===best?'选中':match[i]?'匹配':'不符'}`,
          list(32,j=>cell('',j>=lengths[i]?0:bits[j]!==prefix[i][j]?3:i===best?2:1)))),
        `下一跳 R${best+1}。`+(k?'只比较匹配项的前缀长度。':'/25 要求末字节最高位为 1。')];
    },'每格一位，灰色不比较，橙色为不符位，蓝色为相符位，绿色为选中前缀。/0 无固定位。');
  });

  window.TransformerLabs.register('net-fragment', root => {
    mount(root,{'MTU B':[600,1500,1500,10],'途中':['全部到达','丢失第 2 片']},(mtu,loss)=>{
      const step=Math.floor((mtu-20)/8)*8;
      const count=Math.ceil(2980/step);
      const rows=list(count,i=>{
        const start=i*step, size=Math.min(step,2980-start);
        const missing=loss&&i===1;
        return row(`#${i+1} · ${size+20} B · 偏移 ${start/8} · MF=${+(i<count-1)}`,
          (start?cell('',0,start):'')+cell('',missing?3:2,size)+(2980-start-size?cell('',0,2980-start-size):''));
      });
      return [rows,`${count} 片，额外首部 ${(count-1)*20} B。`+(loss?`缺少 ${step} B，不能交付。`:'数据连续，可以重组。')];
    },'原包 3000 B，允许分片，每片含 20 B 首部。横轴为原始 2980 B 数据，橙色为缺口。偏移单位 8 B，MF=1 表示还有后续。');
  });

})();
