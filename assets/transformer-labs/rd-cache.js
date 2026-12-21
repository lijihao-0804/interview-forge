(() => {
  const seq = n => Array.from({length:n}, (_,i) => i);
  const note = text => '<div class="tl-note">'+text+'</div>';
  const row = (label, cells) => '<div class="rd-ca-row"><span>'+label+'</span><div>'+ (cells.join('') || '∅') +'</div></div>';
  const cell = (value, tone='') => '<span class="rd-ca-cell rd-ca-'+tone+'">'+value+'</span>';
  const bar = (label,value,max,tone='on') => row(label, [
    '<span class="rd-ca-track"><span class="rd-ca-'+tone+'" style="width:'+100*value/max+'%"></span></span>',
    '<span class="tl-num">'+value+'</span>'
  ]);

  // Keep controls mounted while the model changes, including during keyboard input.
  function lab(root, controls, render) {
    root.innerHTML = '<div class="tl-controls"></div><div class="rd-ca-view"></div><div class="tl-result" role="status"></div>';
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
        label.className = 'rd-ca-slider';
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

window.TransformerLabs.register('rd-bloom', root => {
  const hashes={1001:[2,5,8],1002:[0,1,4],1003:[3,6,9],9999:[2,4,6]};
  const saved=new Set([1001]);
  let id=9999;
  lab(root,[...[1002,1003].map(x=>['登记 '+x,()=>saved.add(x),()=>saved.has(x)]),
    ['切换查询',()=>{id=id===9999?1001:9999;}]],()=>{
    const bits=new Set([...saved].flatMap(x=>hashes[x]));
    const miss=hashes[id].filter(x=>!bits.has(x));
    return [note('教学哈希位置固定，每个用户置三位。上排为索引，下排为位值。')+
      row('已登记',[...saved].map(x=>cell(x+' → '+hashes[x].join('/'))))+
      '<div class="rd-ca-bits">'+seq(10).map(i=>'<div>'+i+cell(+bits.has(i),
        hashes[id].includes(i)?bits.has(i)?'ok':'warn':'')+'</div>').join('')+'</div>'+
      row('user:'+id,hashes[id].map(i=>cell(i+(bits.has(i)?' ✓':' ×'),bits.has(i)?'ok':'warn'))),
      miss.length?`位置 ${miss.join('、')} 为零，直接拦截。`:saved.has(id)?'三位均为 1，继续查缓存。本例确实登记过。':'误判！三个位置分别被其他用户置位，仍需查缓存，未命中再查库。'];
  });
});

window.TransformerLabs.register('rd-hot', root => {
  lab(root,[['并发请求',10,100,100,10],['重建毫秒',10,100,60,10],['时刻 ms',0,100,30]],(n,d,t)=>{
    const busy=t<d;
    return [note('同一 Key 在 0 ms 失效，请求同时到达，假设查询等时且可并行，锁不提前过期。')+
      bar('直接查库中',busy?n:0,n,'warn')+bar('持锁查库中',+busy,n)+bar('等待重读',busy?n-1:0,n)+
      bar('已获结果',busy?0:n,n,'ok'),
      `累计查库 ${n} 次 vs 1 次。`+(busy?`还需等 ${d-t} ms 才能复用。`:'重建完成，等待者重新读取并命中。')];
  });
});

window.TransformerLabs.register('rd-ttl', root => {
  // Fixed samples for repeatable comparisons.
  let seed=731;
  const sample=seq(120).map(()=>{seed=seed*16807%2147483647;return seed/2147483647;});
  lab(root,[['抖动上限（秒）',0,120,60,10]],j=>{
    const bins=seq(13).map(()=>0);
    sample.forEach(r=>bins[Math.floor(r*(j+1)/10)]++);
    const peak=Math.max(...bins);
    return [note('120 个 Key 同时写入，TTL = 600 + 均匀随机整数。固定样本，每列从标注秒起算 10 秒。')+
      '<div class="rd-ca-hist">'+bins.map((n,i)=>`<div><span>${n||''}</span><div style="height:${150*n/120}px;background:var(--${n===peak?'warning':'brand'})"></div><span>${600+i*10}</span></div>`).join('')+'</div>',
      `峰值 ${peak} 个（无抖动为 120）。纵轴上限固定为 120。若到期即访问，每个 Key 回源一次，累计仍为 120 次。`];
  });
});

window.TransformerLabs.register('rd-aside', root => {
  let db=10,cache=null,local=null,r=0,w=0;
  const log=[];
  function read() {
    if (!r) {log.push('A 查缓存 '+(cache??'未命中'));r=cache===null?1:3;}
    else if(r===1){local=db;log.push('A 读库 '+db);r++;}
    else {cache=local;log.push('A 回填 '+local);r++;}
  }
  function write() {
    if(!w){db=20;log.push('B 提交 20');}
    else {cache=null;log.push('B 删除缓存');}
    w++;
  }
  lab(root,[['读 A 下一步',read,()=>r===3],['写 B 下一步',write,()=>w===2],
    ['补偿删除',()=>{cache=null;log.push('补删');},()=>w<2||cache===null]],()=>[
    '<div class="rd-ca-time"><span>时刻</span><span>读请求 A</span><span>写请求 B</span>'+
      seq(Math.max(5,log.length)).map(i=>{
        const x=log[i]||'';
        const a=x.startsWith('A');
        return cell('T'+(i+1))+cell(a?x.slice(2):'—',a?'on':'')+
          cell(!a&&x?x.replace('B ',''):'—',!a&&x?'ok':'');
      }).join('')+'</div>'+
    row('数据位置',[cell('DB '+db),cell('A 暂存 '+(local??'—')),cell('Redis '+(cache??'空'),cache!==null&&cache!==db?'warn':'')]),
    cache!==null&&cache!==db?'缓存已过时。补删后可回源，仍需防范在途的旧值回填。':local!==null&&local!==db&&r===2?'A 手里还有旧值，过早删除挡不住稍后的回填。':'初始缓存为空。试着改变提交与回填的顺序。']);
});

window.TransformerLabs.register('rd-lru', root => {
  let keys=[...'ABCD'],last='最右侧 D 最久未使用。';
  lab(root,[...'ABCDE'].map(x=>['访问 '+x,()=>{
    const hit=keys.includes(x);
    keys=[x,...keys.filter(k=>k!==x)];
    last=hit?`${x} 命中，提升到队首。`:`${x} 缺失，加载后淘汰 ${keys.pop()}。`;
  }]),()=>[row('新 → 旧',keys.map((x,i)=>cell(x,i===0?'on':i===3?'warn':'')))+
    note('橙线标出下次淘汰候选。这里用严格 LRU，Redis 实际采用近似采样。'),last]);
});
})();
