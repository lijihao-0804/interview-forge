(() => {
  const seq = n => Array.from({length:n}, (_,i) => i);
  const note = text => '<div class="tl-note">'+text+'</div>';
  const row = (label, cells) => '<div class="rd-da-row"><span>'+label+'</span><div>'+ (cells.join('') || '∅') +'</div></div>';
  const cell = (value, tone='') => '<span class="rd-da-cell rd-da-'+tone+'">'+value+'</span>';
  const bar = (label,value,max,tone='on') => row(label, [
    '<span class="rd-da-track"><span class="rd-da-'+tone+'" style="width:'+100*value/max+'%"></span></span>',
    '<span class="tl-num">'+value+'</span>'
  ]);

  // Keep controls mounted while the model changes, including during keyboard input.
  function lab(root, controls, render) {
    root.innerHTML = '<div class="tl-controls"></div><div class="rd-da-view"></div><div class="tl-result" role="status"></div>';
    const [panel,view,result] = root.children;
    const inputs = controls.map(([name,min,max,start,step]) => {
      const action = typeof min === 'function';
      const el = document.createElement(action ? 'button' : 'input');
      if (action) {
        el.type = 'button';
        el.textContent = name;
        el.onclick = () => { min(); draw(); };
        panel.append(el);
      } else {
        Object.assign(el,{type:'range',min,max,step:step||1,value:start});
        const label = document.createElement('label');
        label.className = 'rd-da-slider';
        const caption = document.createElement('span');
        label.append(caption,el);
        panel.append(label);
        el.oninput = draw;
      }
      return el;
    });
    function draw() {
      const values = inputs.map((el,i) => {
        if (el.type === 'range') {
          el.parentNode.firstChild.textContent = controls[i][0]+' '+el.value;
          return +el.value;
        }
        const [, ,disabled,pressed] = controls[i];
        if (disabled) el.disabled = disabled();
        if (pressed) el.setAttribute('aria-pressed',pressed());
      });
      const [html,message] = render(...values);
      view.innerHTML = html;
      result.textContent = message;
    }
    draw();
  }

window.TransformerLabs.register('rd-backlog', root => {
  lab(root,[['提交量',100,2000,1000,100],['每秒完成',10,50,20,10],['经过秒数',0,200,20]],(n,s,t)=>{
    const done = Math.min(n,s*t);
    return [bar('等待处理',n-done,n,'warn')+bar('已完成',done,n,'ok')+
      note('一次性提交，按整秒出队并完成，无新任务和重试。'),
      `共需 ${Math.ceil(n/s)} 秒，当前还需 ${Math.ceil((n-done)/s)} 秒。队列缓冲了突发请求，吞吐量由 Worker 决定。`];
  });
});

window.TransformerLabs.register('rd-fields', root => {
  let progress=60, status='running', json=60, state=status;
  function task(label,p,s) {
    return row(label,[cell('status '+s,s==='paused'?'on':''),cell('progress '+p,p===75?'ok':''),cell('model deepseek'),cell('user_id 1001')]);
  }
  lab(root,[
    ['A 改为 75',()=>{ progress=json=75; state='running'; },()=>progress===75],
    ['B 暂停',()=>{ status=state='paused'; json=60; },()=>status==='paused']
  ],()=>[note('A、B 都从 running / 60 开始。SET 覆盖整个 JSON，HSET 只改目标字段。')+
    task('String',json,state)+task('Hash',progress,status),
    progress!==json?'B 的旧快照覆盖了 A 的进度。':state!==status?'A 把暂停状态覆盖了。':'两个对象当前一致。独立字段可以分别写入，同一字段仍需处理竞争。']);
});

window.TransformerLabs.register('rd-list', root => {
  let list=[1,2,3], result='左端索引为 0，右端为 −1。';
  lab(root,[
    ['LPUSH 1',()=>{result='长度 '+list.unshift(1);},()=>list.length>=9],
    ['RPUSH 4',()=>{result='长度 '+list.push(4);},()=>list.length>=9],
    ['LPOP',()=>{result='弹出 '+(list.shift()??'nil');}],
    ['RPOP',()=>{result='弹出 '+(list.pop()??'nil');}],
    ['LTRIM -3 -1',()=>{result='移除 '+Math.max(0,list.length-3)+' 条';list=list.slice(-3);}]
  ],()=>[note('左端（头） → 右端（尾）')+
    '<div class="rd-da-deque">'+(list.map((v,i)=>cell('M'+v+'<br/>'+i,i>=list.length-3?'on':'')).join('')||'空列表')+'</div>'+
    note('M1 表示 message1，下方为索引。靛蓝为裁剪保留区，演示最多放 9 条，正文窗口为 20 条。'),`${result} · LLEN = ${list.length}`]);
});

window.TransformerLabs.register('rd-tools', root => {
  const names=['search','python','sql','weather'], a=names.slice(0,3), b=new Set(['search','weather','sql']);
  const show=(label,test)=>'<div class="rd-da-set"><span>'+label+'</span>'+
    names.map(x=>cell(test(x)?x:'—',test(x)?b.has(x)&&a.includes(x)?'ok':'on':'')).join('')+'</div>';
  lab(root,names.map(x=>[x,()=>b.has(x)?b.delete(x):b.add(x),null,()=>b.has(x)]),()=>[
    show('集合 A',x=>a.includes(x))+show('集合 B',x=>b.has(x))+
    show('SINTER',x=>a.includes(x)&&b.has(x))+show('SDIFF A B',x=>a.includes(x)&&!b.has(x)),
    `绿色为共有成员。SUNION 共 ${new Set([...a,...b]).size} 项，重复工具只计一次。`]);
});

window.TransformerLabs.register('rd-rank', root => {
  lab(root,[['B 的 score',0,100,88]],b=>{
    const order=[95,b,82,76,65].map((v,i)=>[v,'ABCDE'[i]]).sort(([x,a],[y,c])=>y-x||(a<c?1:-1));
    return [order.map(([v,x],i)=>bar(`${i+1} · ${x}`,v,100,x==='B'?'ok':'on')).join('')+
      note('绿色为 B。同分时 ZREVRANGE 按成员字节序降序排列。'),
      `前三名 ${order.slice(0,3).map(x=>x[1]).join('、')}。B 的 ZREVRANK = ${order.findIndex(x=>x[1]==='B')}，从 0 开始。`];
  });
});
})();
