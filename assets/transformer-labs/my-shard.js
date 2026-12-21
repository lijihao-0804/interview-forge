(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-shard-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-shard-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const bar = (name, n, max, state=1) => `<div>${name} · <b>${n}</b><div class="my-shard-track"><div class="my-shard-b${state}" style="width:${100*n/Math.max(1,max)}%"></div></div></div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-shard">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-shard-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-shard-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-route', root => {
    mount(root,'四片按编号模 4。买家 0 至 7 各一单，甲为 0，随后全是甲的订单。订单号从 0 连续递增。无全局索引，查询只给甲的买家号。',[
      ['甲追加订单',0,24,12],['分片键',['买家号','订单号']]
    ],(n,key)=>{
      const loads=[0,0,0,0];
      for(let i=0;i<n+8;i++) loads[(key||i<8?i:0)%4]++;
      return [note('✓ 表示查询甲需访问')+loads.map((v,i)=>bar('分片 '+i+(key||!i?' ✓':''),v,n+8,key||!i?2:1)).join(''),
        `最忙分片 ${Math.max(...loads)} 单，是平均值的 ${(Math.max(...loads)*4/(n+8)).toFixed(2)} 倍。查询甲的 ${n+1} 单需访问 ${key?4:1} 片。`];
    });
  });

  window.TransformerLabs.register('my-id', root => {
    mount(root,'缩小的雪花模型，时间差 4 位、机器 2 位、序列 3 位。甲机编号 1，乙独立计数；两机同毫秒请求等量，序列从 0 起，不回拨。',[
      ['毫秒差',0,14,5],['乙机器号',0,3,2],['每机请求',1,12,9]
    ],(t,m,n)=>{
      const k=Math.min(n,8), bits=(x,w)=>x.toString(2).padStart(w,'0');
      const block=(name,id)=>note(name+' 当毫秒最后一个编号 '+(32*t+8*id+k-1))+
        grid(box(bits(t,4),1),box(bits(id,2),m===1?3:2),box(bits(k-1,3),1));
      return [note('时间差 ｜ 机器 ｜ 序列')+block('甲',1)+block('乙',m)+bar('每机已用序列',k,8),
        `本毫秒发出 ${2*k} 个，重复 ${m===1?k:0} 个，每机还需等下一毫秒处理 ${n-k} 个。机器号必须互异。`];
    });
  });

  window.TransformerLabs.register('my-merge', root => {
    mount(root,'三片按唯一订单号降序，号越大越新。取各片前 K 条后统一归并，固定数据可直接核对真值。',[
      ['每片取几条',1,4,2],['新订单分布',['集中在甲','均匀分散']]
    ],(k,even)=>{
      const shards=even?[[12,9,6,3],[11,8,5,2],[10,7,4,1]]:[[12,11,10,9],[8,6,4,2],[7,5,3,1]];
      const top=shards.flatMap(s=>s.slice(0,k)).sort((a,b)=>b-a).slice(0,4);
      const missed=[12,11,10,9].filter(v=>!top.includes(v));
      return [shards.map((s,i)=>grid(box('甲乙丙'[i]),...s.map((v,j)=>box(v,j<k?1:v>=9?3:0)))).join('')+
        note('↓ 合并候选后截取前四')+strip(top,x=>x>=9?2:3),
        `传输 ${3*k} 条，遗漏 ${missed.length} 条${missed.length?'（'+missed.join('、')+'）':''}。每片取足 4 条可保证任意分布下的正确性。`];
    });
  });
})();
