(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-engine-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-engine-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-engine">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-engine-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-engine-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-pipeline', root => {
    mount(root,'12 单中偶数单已付。按主键顺序取前 N 单，二级索引为（已付标记，订单号）。仅计访问的数据条目。',[
      ['执行条件',['无二级索引','使用覆盖索引','拼错 SELECT']],['最多返回',1,6,3]
    ],(mode,n)=>{
      const fail=mode===2, count=fail?0:mode?n:2*n;
      const ids=seq(12,i=>i+1).sort((a,b)=>mode===1?a%2-b%2:0);
      return [box(`${fail?'SELEC':'SELECT'} id FROM orders WHERE paid=1 ORDER BY id LIMIT ${n}`)+
        strip(['连接','解析','优化','执行'],(_,i)=>fail&&i>=1?i===1?3:0:1)+
        note(fail?'解析失败，未调用引擎':mode?'↓ InnoDB 从已付段起读':'↓ InnoDB 顺扫主键，执行器过滤')+
        [0,6].map(k=>strip(ids.slice(k,k+6),(x,i)=>k+i<count?x%2?3:2:0)).join(''),
        `访问 ${count} 条，过滤 ${fail?0:count-n} 条，返回 ${fail?0:n} 条。${fail?'先修复语法。':'凑够 LIMIT 即停。'}`];
    });
  });

  window.TransformerLabs.register('my-directory', root => {
    mount(root,'用四组各四条的有序订单模拟页内查找，槽存组末键，略去哨兵。先找首个不小于目标的槽，再从组头顺查。',[
      ['订单号',1,32,19]
    ],x=>{
      const ends=[8,16,24,32], trace=[];
      let l=0,r=4;
      while(l<r){
        const m=(l+r)>>1;
        trace.push(ends[m]);
        if(ends[m]<x) l=m+1;
        else r=m;
      }
      const stop=Math.ceil(x/2)*2;
      return [note('槽比较顺序 '+trace.join(' → '))+strip(ends,(v,i)=>i===l?2:trace.includes(v)?1:0)+
        seq(4,k=>strip(seq(4,i=>8*k+2*i+2),v=>k!==l||v>stop?0:v===stop?v===x?2:3:1)).join(''),
        `二分 ${trace.length} 次，组内 ${(stop-l*8)/2} 次，${stop===x?'找到订单 '+x:'遇到 '+stop+'，确认缺失'}。从页头顺查需 ${stop/2} 次。`];
    });
  });

  window.TransformerLabs.register('my-pool', root => {
    mount(root,'空池起步，读订单叶页。用普通 LRU 近似，左端最近使用，不模拟分区、预读和脏页。',[
      ['可容纳页数',2,5,3],['读取次数',1,10,7]
    ],(cap,n)=>{
      const pool=[], log=[];
      let misses=0;
      for(const p of [1,2,1,3,4,1,2,5,1,2].slice(0,n)){
        const i=pool.indexOf(p);
        if(i<0) misses++;
        else pool.splice(i,1);
        pool.unshift(p);
        const out=pool.length>cap?pool.pop():0;
        log.push(grid(box(p+(i<0?' 读盘':' 命中'),i<0?3:2),...seq(cap,j=>box(pool[j]||'·',j?0:1)))+(out?note('淘汰页 '+out):''));
      }
      return [note('请求 ↓ ｜ 每次访问后的缓存，左新右旧')+log.join(''),
        `读盘 ${misses} 页，命中 ${n-misses} 次，命中率 ${Math.round(100*(n-misses)/n)}%。`];
    });
  });
})();
