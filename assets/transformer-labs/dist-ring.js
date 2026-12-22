(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const list = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-ring"><div class="tl-controls">' +
      fields.map(([name,a,b,v]) => '<label>' + name + (typeof a === 'string'
        ? '<select>' + a.split('|').map((s,i) => '<option value="'+i+'">'+s+'</option>').join('') + '</select>'
        : ' <b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">') + '</label>').join('') +
      Object.keys(actions).map(s => '<button type="button">'+s+'</button>').join('') +
      '</div><div class="dist-view"></div><div class="tl-result" aria-live="polite"></div></div>';
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.dist-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input', update));
    root.querySelectorAll('button').forEach((el,i) => el.addEventListener('click', () => {
      Object.values(actions)[i]();
      update();
    }));
    update();
  }

  window.TransformerLabs.register('dist-mod', root => {
    mount(root,[['旧分片数',2,8,7]],n=>{
      const total=n*(n+1),keys=list(total,i=>i);
      const map=fn=>'<div class="dist-map" style="grid-template-columns:repeat('+(n+1)+',1fr)">'+keys.map(i=>box(fn(i),fn(i)!==i%n)).join('')+'</div>';
      const slot=i=>i<n?n:i%n;
      return [note(`连续 ${total} 个哈希值，原归属为除以 ${n} 的余数。格中为新分片号，深色需搬迁。固定槽从每台各交出首槽。`)+
        '重新取模'+map(i=>i%(n+1))+'固定槽'+map(slot),
        `取模移动 ${n*n}/${total}，固定槽移动 ${n}/${total}，相差 ${(100*(n-1)/(n+1)).toFixed(1)} 个百分点。假设每槽一键且等大。`];
    });
  });

  window.TransformerLabs.register('dist-successor', root => {
    mount(root,[['键位置',0,99,94],['拓扑','甲乙丙|加入丁']],(k,add)=>{
      const points=add?[10,35,55,80]:[10,35,80], names=add?'甲乙丁丙':'甲乙丙';
      const i=Math.max(0,points.findIndex(p=>p>=k)), end=points[i], start=points.at(i-1);
      function xy(p,r){
        const a=p*Math.PI/50;
        return [110+r*Math.sin(a),110-r*Math.cos(a)];
      }
      const [x,y]=xy(k,70),[a,b]=xy(end,70),d=(end-k+100)%100;
      return [note('环有 100 个整数位置，正上为 0，顺时针递增。中心指针指键，粗弧为查找路径。')+
        `<svg class="dist-wheel" viewBox="0 0 220 220" aria-hidden="true">
          <circle cx="110" cy="110" r="70" fill="none" stroke="currentColor"/>
          <path d="M110 110 L${x} ${y}" stroke="currentColor" stroke-dasharray="4 2"/>
          <path d="M${x} ${y} A70 70 0 0 1 ${a} ${b}" stroke="var(--brand)" stroke-width="6" fill="none"/>
          ${points.map((p,j)=>{
            const [u,v]=xy(p,70),[l,h]=xy(p,90);
            return `<circle cx="${u}" cy="${v}" r="${j===i?7:4}"/><text x="${l}" y="${h+4}">${names[j]}${p}</text>`;
          }).join('')}<circle cx="${x}" cy="${y}" r="3" fill="var(--panel)" stroke="currentColor"/></svg>`,
        `前进 ${d} 格到${names[i]}，负责（${start}，${end}]，左开右闭${start>end?'，跨过零点':''}。${add?'丁接收丙原来的 36 至 55，共 20 格。':'试试恰好命中 80 和越过它的 81。'}`];
    });
  });

  window.TransformerLabs.register('dist-balance', root => {
    mount(root,[['每台虚拟点',1,32,4],['种子',1,20,3],['热键流量占比（%）',0,90,60]],(v,seed,hot)=>{
      let state=seed;
      const random=()=> (state=Math.imul(1664525,state)+1013904223>>>0)/2**32;
      const points=list(v*3,i=>({pos:random(),node:i%3})).sort((a,b)=>a.pos-b.pos);
      const counts=[0,0,0];
      const owner=x=>(points.find(p=>p.pos>=x)||points[0]).node;
      for(let i=0;i<1000;i++) counts[owner(i/1000)]++;
      const target=owner(.7315),load=counts.map((n,i)=>n*(100-hot)/1000+(i===target?hot:0));
      return [note('固定种子生成三台机器的环，1000 个等距普通键平分剩余流量。另一个热键落在'+'甲乙丙'[target]+'。')+
        load.map((p,i)=>bar(`${'甲乙丙'[i]} · 普通键 ${counts[i]}，流量 ${p.toFixed(1)}%`,p,100)).join(''),
        `最忙节点负载为平均值的 ${(Math.max(...load)*3/100).toFixed(2)} 倍。增加虚拟点未必每次都更均匀，同一个键仍只去一台。`];
    });
  });

  window.TransformerLabs.register('dist-copies', root => {
    mount(root,[['选点方式','连续三点|跳过同机|跳过同架'],['故障','第一架下线|甲下线|无']],(m,f)=>{
      const nodes=[0,0,1,2,3],rack=[1,1,2,3],seen=new Set(),taken=[];
      const view=nodes.map((x,i)=>{
        const key=m===0?i:m===1?x:rack[x], pick=seen.size<3&&!seen.has(key);
        if(pick){seen.add(key);taken.push(x);}
        return box('甲乙丙丁'[x]+'<br>架'+rack[x]+'<br>'+(pick?'选':'跳'),pick);
      });
      const live=new Set(taken.filter(x=>f===2||(f?x!==0:rack[x]!==1)));
      return [note('从键位置顺时针搜索，目标三份。每台机器对同一键只存一份。')+row(...view),
        `选中 ${new Set(taken).size} 台物理机，覆盖 ${new Set(taken.map(x=>rack[x])).size} 个机架。故障后还有 ${live.size} 台持有数据。`];
    });
  });

  window.TransformerLabs.register('dist-move', root => {
    mount(root,[['目标进度',5,10,9],['源端','仍接受写入|已封写并排空'],['切换策略','强制开放|满足条件才开放']],(n,sealed,guard)=>{
      const ready=sealed&&n===10, open=!guard||ready;
      return [note('快照到 5，源端已到 10，第 10 条为支付成功。只考虑顺序复制，封写持久有效，切换时原子授予新代权限。')+
        ['源','目标'].map((s,i)=>s+' · '+((i?open:!sealed)?'可写':'只读')+
          row(...list(6,j=>box(j+5,!i||j+5<=n)))).join(''),
        `差 ${10-n} 条，当前 ${+open+ +!sealed} 个写入口。${!open?'暂缓切换，先封源再追平。':!sealed?'新旧双写，追平瞬时位置也挡不住下一笔旧写。':!ready?'新主缺少支付结果。':'已追到最终位置，可以接管。'}`];
    });
  });
})();
