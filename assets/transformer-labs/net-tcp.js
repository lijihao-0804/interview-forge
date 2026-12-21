(() => {
  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
  const cell = (label, tone = 0, size = 1) =>
    '<span class="net-tcp-cell" data-tone="' + tone + '" style="flex:' + size + ' 1 0%">' + label + '</span>';
  const strip = parts => '<div class="net-tcp-strip">' + parts + '</div>';
  const row = (label, parts) => '<div class="net-tcp-row"><div>' + label + '</div>' + strip(parts) + '</div>';
  const bar = (label, value, max, tone = 1) => row(label,
    (value ? cell('', tone, value) : '') + (max > value ? cell('', 0, max - value) : ''));

  // Range definitions contain min, max, initial value and optional step.
  // A string array supplies discrete options. A function supplies a local action.
  function mount(root, fields, draw, note) {
    const controls = document.createElement('div');
    controls.className = 'tl-controls net-tcp-controls';
    const plot = document.createElement('div');
    plot.className = 'net-tcp-plot';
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

  window.TransformerLabs.register('net-handshake', root => {
    mount(root,{'发到第几步':[0,3,2],'客户端 x':[100,900,100,100],'第三步':['正常','丢失']},(n,x,lost)=>{
      const lines=[`SYN · seq=${x} →`,`← SYN+ACK · seq=5000 · ack=${x+1}`,`ACK · seq=${x+1} · ack=5001 ${lost?'×':'→'}`];
      const done=n===3&&!lost;
      return [strip(cell('客户端',1)+cell('服务端',1))+
        list(3,i=>strip(cell(lines[i],i>=n?0:i===2&&lost?3:2)))+
        strip(cell(n>=2?'ESTABLISHED':n?'SYN_SENT':'CLOSED',n>=2?2:1)+cell(done?'ESTABLISHED':n>=2?'SYN_RCVD':'LISTEN',done?2:1)),
        n===3&&lost?'服务端尚未确认自己的 SYN 已送达，之后可能重发 SYN+ACK。':`双方首个数据字节序号分别为 ${x+1}、5001，纯 ACK 不消耗序号。`];
    },'服务端 y=5000，无数据。灰色尚未发送，绿色已到达，橙色丢失。第二步包含服务端处理 SYN。');
  });

  window.TransformerLabs.register('net-ack', root => {
    const seen=new Set();
    const seq=i=>1000+500*i;
    const actions={};
    for(let i=0;i<5;i++) actions['送 '+seq(i)]=()=>seen.add(i);
    mount(root,actions,()=>{
      let head=0;
      while(seen.has(head)) head++;
      const ranges=[];
      for(let i=head;i<5;i++){
        if(!seen.has(i)) continue;
        const start=i;
        while(seen.has(i+1)) i++;
        ranges.push(`[${seq(start)}, ${seq(i+1)})`);
      }
      return [strip(list(5,i=>cell(seq(i)+'<br>'+(i<head?'连续':seen.has(i)?'暂存':'缺'),i<head?2:seen.has(i)?1:0)))+
        bar('可交付 '+head*500+' B',head,5,2),
        `ACK=${seq(head)} · 乱序块 ${ranges.join('、')||'无'}`];
    },'每段 500 B，起点 1000。重复段不重复计数。ACK 指向首个缺失字节，乱序区间右端不含。');
  });

  window.TransformerLabs.register('net-retransmit', root => {
    mount(root,{'后续到达段数':[0,4,3],'RTO ms':[200,1000,500,50]},(n,rto)=>{
      const fast=n>=3;
      const t=fast?150:rto;
      return [row('起始序号',cell('1500<br>丢失',3)+list(4,i=>cell(2000+500*i,i<n?1:0)))+
        row('重复 ACK',cell('—')+list(4,i=>cell(i<n?'#'+(i+1):'·',i<n?i===2?2:1:0)))+
        bar('计时器 '+rto+' ms',rto,1000,3)+bar('重发 '+t+' ms',t,1000,2),
        `已有 ACK=1500。${fast?'第 3 个重复 ACK 到达，快速重传':'重复 ACK 不足 3 个，等待 RTO'}，重发 [1500, 2000)。`];
    },'经典简化模型，从计时起每 50 ms 收到一次重复确认，灰色段未发送。假设重传响应晚于这些重复 ACK，时间轴 1 秒。');
  });

  window.TransformerLabs.register('net-window', root => {
    mount(root,{'已确认块数':[0,5,3],'rwnd 块':[0,7,5],'cwnd 块':[1,7,4]},(a,r,c)=>{
      const limit=Math.min(r,c), free=Math.max(0,limit-(5-a));
      return [strip(list(12,i=>cell(i+1,i<a?2:i<5?3:i<a+limit?1:0)))+
        row('可用上限',list(12,i=>cell(i>=a&&i<a+limit?'↔':'·',i>=a&&i<a+limit?1:0))),
        `min(${r}, ${c}) = ${limit} 块，在途 ${5-a} 块，还能发 ${free} 块。`+(limit<5-a?'上限收缩，已发数据仍在途。':'')];
    },'已发送 1～5，每块 1000 B。绿为已确认，橙为在途，蓝为可发，灰为窗口外。忽略重传与探测。');
  });

  window.TransformerLabs.register('net-congestion', root => {
    mount(root,{'第几轮末丢包':[5,10,7],'反馈':['三个重复 ACK','RTO 超时','无丢包']},(at,mode)=>{
      let w=1, threshold=8;
      const history=[];
      for(let r=1;r<=14;r++){
        const drop=mode!==2&&r===at;
        history.push({w,drop,slow:w<threshold});
        if(drop){
          threshold=Math.max(w/2,2);
          w=mode===1?1:threshold;
        }else w=w<threshold?Math.min(w*2,threshold):w+1;
      }
      const chart='<div class="net-tcp-chart">'+history.map(({w,drop,slow})=>
        `<div style="height:${w*6}px;background:var(--${drop?'warning':slow?'brand':'success'})" title="${w} MSS"></div>`).join('')+'</div>';
      return [chart+'各轮 MSS · '+history.map(h=>h.w).join(' → '),
        `最终 ssthresh=${threshold} MSS。`+(mode===2?'达到门限后每 RTT 加 1。':`第 ${at+1} 轮从 ${history[at].w} MSS 开始。`)];
    },'每柱一 RTT，蓝为慢启动，绿为拥塞避免，橙为丢包轮。假设满窗、单段丢失，门限取在途量一半，略去快速恢复临时膨胀，按轮近似。');
  });

  window.TransformerLabs.register('net-boundary', root => {
    mount(root,{'每次最多读取 B':[1,10,3]},n=>{
      const words=['Hello','World'];
      const stream=words.join('');
      const reads=Math.ceil(10/n);
      return ['发送'+strip(words.map(w=>cell(w,1)).join(''))+
        'TCP · 每格一次 recv'+strip(list(reads,i=>{
          const chunk=stream.slice(i*n,i*n+n);
          return cell(chunk,2,chunk.length);
        }))+'UDP · 每行一次 recvfrom'+words.map(w=>strip(cell(w.slice(0,n),2,Math.min(n,5))+(n<5?cell(w.slice(n),3,5-n):''))).join(''),
        `TCP 读 ${reads} 次，无丢字节。UDP 读 2 次，截去 ${Math.max(0,5-n)*2} B。`];
    },'ASCII，数据已全部到达。假设 TCP 每次尽量读满，UDP 采用 Linux 普通接收语义，橙色尾部被丢弃。');
  });

})();
