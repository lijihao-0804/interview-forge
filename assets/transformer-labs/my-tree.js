(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const grid = (...items) => `<div class="my-tree-grid">${items.join('')}</div>`;
  // 1 表示经过或占用，2 表示选中或成功，3 表示冲突或丢弃。
  const box = (value, state=0) => `<div class="my-tree-b${state}">${value}</div>`;
  const strip = (items, mark) => grid(...items.map((x,i) => box(x, mark(x,i))));
  const bar = (name, n, max, state=1) => `<div>${name} · <b>${n}</b><div class="my-tree-track"><div class="my-tree-b${state}" style="width:${100*n/Math.max(1,max)}%"></div></div></div>`;
  const note = text => `<div class="tl-note">${text}</div>`;

  function mount(root, assumption, fields, draw) {
    root.innerHTML = `<div class="my-tree">
      ${note('MySQL 8.0 · InnoDB 教学简化｜'+assumption)}
      <div class="tl-controls">${fields.map(([label,a,b,v]) =>
        `<label>${label}${Array.isArray(a)
          ? '<select>'+a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>'
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="my-tree-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [diagram, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.my-tree-view').innerHTML = diagram;
      root.querySelector('.tl-result').textContent = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('my-height', root => {
    mount(root,'16 KiB 页按 14400 字节可用计算，内节点每个孩子占 18 字节，定长行含开销，按紧密装填估算。',[
      ['行宽（字节）',100,1200,360],['订单（万）',1,100,3]
    ],(size,n)=>{
      const rows=Math.floor(14400/size), levels=[Math.ceil(n*10000/rows)];
      while(levels[0]>1) levels.unshift(Math.ceil(levels[0]/800));
      const tiers=levels.map((v,i)=>{
        const title=i===0?'根页':i===levels.length-1?'叶页':'中间页';
        return `<div class="my-tree-tier" style="width:${100*(i+1)/levels.length}%">${box(title+' × '+v,i?1:2)}</div>`;
      });
      return [tiers.join('<div class="my-tree-tier">↓</div>')+
        bar('一张叶页已排入整行的字节数',rows*size,14400),
        `每叶 ${rows} 行，扇出 800，两层最多 ${rows*800} 行。当前点查经过 ${levels.length} 层，缓存命中可减少读盘。`];
    });
  });

  window.TransformerLabs.register('my-seek', root => {
    mount(root,'订单主键闭区间，根中分隔键归右侧。只计定位和区间覆盖页，省略终止探测。',[
      ['起点',10,90,30],['跨度',0,45,14]
    ],(a,d)=>{
      const b=a+d, page=x=>x<40?0:x<70?1:2, p=page(a), q=page(b);
      let hits=0;
      return [box('根　40 ｜ 70',1)+
        `<svg aria-hidden="true" width="100%" height="36" viewBox="0 0 300 36" preserveAspectRatio="none">${seq(3,i=>`<path d="M150 0 L${50+i*100} 36" stroke="var(--${i===p?'brand':'line'})" stroke-width="3"/>`).join('')}</svg>`+
        grid(...seq(3,i=>box('页 '+(i+1)+(i>=p&&i<q?' →':'')+seq(3,j=>{
          const x=10+30*i+10*j, hit=x>=a&&x<=b;
          if(hit) hits++;
          return grid(box(x,hit?2:0));
        }).join(''),i>=p&&i<=q?1:0))),
        `[${a}, ${b}] 命中 ${hits} 单。先读根和页 ${p+1}，再沿叶链多读 ${q-p} 页。`];
    });
  });

  window.TransformerLabs.register('my-split', root => {
    mount(root,'每叶最多四键，溢出按左二右三分配，父页有空间。实际分裂点受插入方向、字节占用等影响。',[
      ['新订单号',['25','5','45','55','85']]
    ],i=>{
      const x=[25,5,45,55,85][i], pages=[[10,20,30,40],[50,70,80]];
      const tree=()=>box('根 ↓ '+pages.slice(1).map(p=>p[0]).join(' ｜ '),1)+
        `<svg aria-hidden="true" width="100%" height="24" viewBox="0 0 300 24" preserveAspectRatio="none">${pages.map((p,j)=>
          `<path d="M150 0 L${300*(j+.5)/pages.length} 24" stroke="var(--${p.includes(x)?'success':'line'})" stroke-width="3"/>`).join('')}</svg>`+
        grid(...pages.map(p=>box(seq(4,j=>grid(box(p[j]??'空',p[j]===x?2:0))).join(''),p.includes(x)?1:0)));
      const before=tree(), leaf=pages[+(x>=50)];
      leaf.push(x);
      leaf.sort((a,b)=>a-b);
      if(leaf.length>4) pages.splice(1,0,leaf.splice(2));
      return [before+note('↓ 插入 '+x+'，叶页按从左到右链接')+tree(),
        pages.length===3?`新增 1 页，复制右半首键 ${pages[1][0]} 到父页，该键仍保留在叶层。`:'右页还有空位，新增 0 页，父页不变。'];
    });
  });

  window.TransformerLabs.register('my-cover', root => {
    mount(root,'按买家查订单，二级叶存买家和主键。假定版本直接可见，不考虑额外可见性检查和批量回表。',[
      ['返回列',['订单号和金额','仅订单号']],['买家',['甲','乙']]
    ],(cover,u)=>{
      const ids=u?[2,6]:[1,3,4,5], buyer=u?'乙':'甲', pages=new Set(ids.map(x=>Math.ceil(x/3)));
      return [note('二级叶 · 买家 / 主键')+strip(ids.map(x=>buyer+' / '+x),()=>1)+
        note(cover?'直接返回 ↑':'↓ 按主键取金额（元）')+
        seq(2,k=>grid(box('主键页 '+(k+1),!cover&&pages.has(k+1)?1:0),...seq(3,j=>{
          const id=k*3+j+1;
          return box(id+'号<br>'+id*20+'元',!cover&&ids.includes(id)?2:0);
        }))).join(''),
        `返回 ${ids.length} 单，回表 ${cover?0:ids.length} 次，涉及 ${cover?0:pages.size} 张聚簇叶页。${cover?'主键已被覆盖。':'同页的多笔订单可复用缓存。'}`];
    });
  });

  window.TransformerLabs.register('my-prefix', root => {
    mount(root,'按（买家，状态，日）排序，固定查第 2 日。只用连续等值前缀定位，忽略跳跃扫描及边界探测。',[
      ['买家',['甲','不限']],['状态',['已付','不限']]
    ],(a,b)=>{
      let scan=0, hit=0;
      const chart=seq(4,i=>{
        const user=i<2?'甲':'乙', paid=i%2, visit=a||i<2&&(b||paid);
        return grid(box(user+(paid?'已付':'待付'),visit?1:0),...seq(3,j=>{
          const ok=visit&&(b||paid)&&j===1;
          if(visit) scan++;
          if(ok) hit++;
          return box((j+1)+'日'+(ok?' ✓':''),ok?2:visit?1:0);
        }));
      }).join('');
      return [note('高亮行是扫描范围，✓ 为最终命中')+chart,
        `定位前缀 ${a?0:b?1:3} 列，检查 ${scan} 项，命中 ${hit} 项，其余 ${scan-hit} 项被过滤。`];
    });
  });

  window.TransformerLabs.register('my-icp', root => {
    mount(root,'二级索引（日，已付标记），每天一单，查日期不早于下界的已付订单金额。固定日期范围访问。',[
      ['引擎过滤',['关闭下推','开启下推']],['起始日',1,8,2]
    ],(on,d)=>{
      const days=seq(8,i=>i+1), paid=x=>x%3===0, n=9-d, k=days.filter(x=>x>=d&&paid(x)).length, fetch=on?k:n;
      return [note('日号 · ✓ 已付')+strip(days.map(x=>x+(paid(x)?'✓':'')),(_,i)=>i+1>=d?1:0)+
        bar('读索引项',n,8)+bar('↓ 回表取金额',fetch,8,3)+bar('↓ 返回已付单',k,8,2),
        `引擎提前排除 ${n-fetch} 单，服务层再过滤 ${fetch-k} 单。与关闭下推相比少回表 ${n-fetch} 次。`];
    });
  });
})();
