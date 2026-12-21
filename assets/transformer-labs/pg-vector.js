(() => {
  'use strict';

  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i));
  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-vector-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-vector-row">${items.join('')}</div>`;
  const bar = (label, n, max, state = 'on') =>
    `<div class="pg-vector-bar"><span>${label}</span><span><i class="pg-vector-${state || 'base'}" style="width:${100*n/max}%"></i></span><b class="tl-num">${n}</b></div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-vector">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-vector-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-vector-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-distance', root => {
    mount(root,[['角度 °',0,90,25],['长度',1,5,2],['升序依据',['余弦距离 &lt;=&gt;','L2 &lt;-&gt;','负内积 &lt;#&gt;']]],(angle,r,m)=>{
      const a=angle*Math.PI/180, x=r*Math.cos(a),y=r*Math.sin(a);
      const points=[[1,1],[4,1],[1,4],[3,3]].map(([u,v],i)=>{
        const dot=u*x+v*y;
        return {u,v,id:'ABCD'[i],d:[1-dot/(r*Math.hypot(u,v)),Math.hypot(u-x,v-y),-dot][m]};
      }).sort((a,b)=>a.d-b.d);
      const tip=(u,v,label,color)=>`<g transform="translate(${20+u*33} ${190-v*33})"><circle r="4" fill="var(--${color})"/><text x="${label==='Q'?-10:6}" y="${label==='Q'?15:-5}" fill="var(--text)">${label}</text></g>`;
      const svg=`<svg viewBox="0 0 222 210" role="img" aria-label="二维向量，查询坐标 ${x.toFixed(2)}, ${y.toFixed(2)}">
        ${list(6,i=>`<path stroke="var(--line)" d="M20 ${190-i*33}h165 M${20+i*33} 190v-165"/>`).join('')}
        ${points.map(({u,v,d,id})=>`<path stroke="var(--${d-points[0].d<1e-9?'success':'muted'})" stroke-dasharray="3 3" d="M20 190L${20+33*u} ${190-33*v}"/>`+tip(u,v,id,d-points[0].d<1e-9?'success':'muted')).join('')}
        <path stroke="var(--brand)" stroke-width="3" d="M20 190L${20+x*33} ${190-y*33}"/>${tip(x,y,'Q','brand')}</svg>`;
      return [note('每格 1，实线 Q 为查询，绿色端点为并列或单独最优。')+svg+
        row(...points.map(p=>cell(`${p.id}<br>${Number(p.d.toFixed(3))}`,p.d-points[0].d<1e-9?'ok':''))),
        `Q = (${x.toFixed(2)}, ${y.toFixed(2)})。${['A 和 D 同向，余弦距离相同。','比较两个端点之间的直线距离。','负内积越小，点积越大。'][m]}`];
    });
  });

  window.TransformerLabs.register('pg-probes', root => {
    mount(root,[['查询坐标',0,30,10],['probes',1,3,1]],(q,p)=>{
      const centers=[5,15,25], order=(a,b)=>Math.abs(a-q)-Math.abs(b-q)||a-b;
      const chosen=[...centers].sort(order).slice(0,p);
      const groups=[[1,5,9],[11,15,19],[21,25,29]];
      const top=xs=>xs.sort(order).slice(0,3), gold=top(groups.flat()), found=top(groups.flatMap((xs,i)=>chosen.includes(centers[i])?xs:[]));
      const hits=found.filter(x=>gold.includes(x)).length;
      return [note('▼ 为查询位置（轴从 0 到 30），三个固定簇，L2 同距取较小坐标。靛蓝为探测簇，绿为召回，虚线为漏掉的真近邻。')+
        `<div class="pg-vector-axis"><b style="left:calc((100% - 1em) * ${q/30})">▼</b></div>`+
        row(...centers.map((c,i)=>cell(`中心 ${c}`,chosen.includes(c)?'on':'')))+
        row(...groups.map(xs=>row(...xs.map(x=>cell(x,gold.includes(x)?found.includes(x)?'ok':'bad':found.includes(x)?'on':'')))))+
        bar('命中数',hits,3,'ok'),
        `精确 [${gold.join(', ')}]，近似 [${found.join(', ')}]。比较 ${3*p} 个候选，Recall@3 = ${hits}/3。`];
    });
  });
})();
