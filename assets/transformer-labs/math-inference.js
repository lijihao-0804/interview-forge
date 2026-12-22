(() => {
  'use strict';

  const ink = 'currentColor', blue = 'var(--brand)', red = 'var(--math-alt)';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const join = (n, fn) => list(n, fn).join('');
  const sum = a => a.reduce((s, x) => s + x, 0);
  const f = (x, n = 4) => String(+x.toFixed(n));
  const X = [[0,1],[1,0],[3,4],[4,3]];
  const line = (x,y,u,v,c=ink,w=1.5,d='') =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" stroke-width="${w}" stroke-dasharray="${d || 'none'}"/>`;
  const dot = (x,y,c=blue,r=4) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
  const rect = (x,y,w,h,c=blue,o=1) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" opacity="${o}"/>`;
  const txt = (x,y,t,c=ink) => `<text x="${x}" y="${y}" fill="${c}" text-anchor="middle">${t}</text>`;
  const path = (points,c=blue,fill='none') =>
    `<polyline points="${points.join(' ')}" fill="${fill}" stroke="${c}" stroke-width="2"/>`;
  const curve = (fn,c=blue,n=120) => path(list(n+1,i=>fn(i/n)),c);
  const axis = (left,right) => line(24,156,276,156)+txt(24,175,left)+txt(276,175,right);
  const bin = (n,k,p) => {
    if (k>n) return 0;
    let b = p**k * (1-p)**(n-k);
    for (let j=1;j<=k;j++) b *= (n+1-j)/j;
    return b;
  };

  function mount(root, fields, caption, draw) {
    root.innerHTML = `<div class="math-inference">
      <div class="tl-controls">${fields.map(([label,a,b,v,step=1]) =>
        `<label>${label}${Array.isArray(a)
          ? `<select>${a.map((s,i)=>`<option value="${i}">${s}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" step="${step}" value="${v}">`}</label>`
      ).join('')}</div>
      <svg viewBox="0 0 300 182" role="img" aria-label="${caption}"></svg>
      <div class="tl-note">${caption}</div>
      <div class="tl-result" aria-live="polite"></div></div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [figure, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return +el.value;
      }));
      root.querySelector('svg').innerHTML = figure;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('math-likelihood', root => {
    mount(root, [["四次中点击数",0,4,2],["候选 p",0,1,0.5,0.01]],
      '独立同分布。横轴为候选概率，曲线为指定序列似然除以其峰值，虚线标峰位。', (k,p)=>{
       const L=x=>x**k*(1-x)**(4-k),m=k/4,y=x=>156-132*L(x)/L(m);
       return [axis(0,1)+line(24+252*m,24,24+252*m,156,ink,1,'3 3')+curve(t=>[24+252*t,y(t)])+dot(24+252*p,y(p),red,6),
       `最大似然估计 ${m}，峰值 ${f(L(m),6)}。候选似然 ${+L(p).toPrecision(5)}，相对峰值 ${f(100*L(p)/L(m),3)}%。`];
      });
  });

  window.TransformerLabs.register('math-shrink', root => {
    mount(root, [["真实 p",0.05,0.95,0.5,0.05],["两侧各加次数",1,4,1]],
      '四次独立试验。上为样本比例，下为对称加数估计，橙段表示偏差平方，其余为方差。', (p,a)=>{
       const v=p*(1-p)/4,w=4*p*(1-p)/(4+2*a)**2,b=((4*p+a)/(4+2*a)-p)**2,scale=244/Math.max(v,w+b);
       return [txt(150,26,`原比例　${f(v,6)}`)+rect(28,39,scale*v,26)+txt(150,111,`收缩后　${f(w+b,6)}`)+rect(28,124,scale*w,26)+rect(28+scale*w,124,scale*b,26,red),
       `T=(K+${a})/${4+2*a}，均方误差 ${f(w,6)} + ${f(b,6)} = ${f(w+b,6)}，${w+b<v?'低于':w+b>v?'高于':'等于'}原比例。`];
      });
  });

  window.TransformerLabs.register('math-tail', root => {
    mount(root, [["观察点击数",0,4,2]],
      '事前固定四次独立试验，原假设 p=0.25，备择 p>0.25。橙色右尾含观察值，柱顶为分子。', k=>{
       const a=list(5,i=>bin(4,i,.25)*256),n=sum(a.slice(k));
       return [join(5,i=>rect(20+i*57,149-a[i],32,a[i],i>=k?red:blue)+txt(36+i*57,140-a[i],a[i])+txt(36+i*57,171,i)),
       `p 值 = ${n}/256 = ${f(n/256,8)}，在 5% 水平${n/256<=.05?'拒绝':'不能拒绝'}原假设。`];
      });
  });

  window.TransformerLabs.register('math-wilson', root => {
    mount(root, [["观察点击数",0,4,2],["假设真实 p",0,1,0.5,0.01]],
      '四次独立试验，名义 95% 威尔逊区间。竖线是真值，橙段漏盖，粗段是本次观测。', (k,p)=>{
       const z=1.96,d=4+z*z;
       let coverage=0,bounds='';
       const fig=join(5,i=>{
         const c=(i+z*z/2)/d,h=z*Math.sqrt(i*(1-i/4)+z*z/4)/d,l=c-h,r=c+h,y=18+31*i;
         const ok=l<=p+1e-12&&r>=p-1e-12;
         if(ok)coverage+=bin(4,i,p);
         if(i===k)bounds=`[${f(l)}, ${f(r)}]`;
         return txt(12,y+5,i)+line(24+252*l,y,24+252*r,y,ok?blue:red,i===k?9:3)+dot(24+63*i,y,ink,3);
       });
       return [axis(0,1)+fig+line(24+252*p,6,24+252*p,150,ink),
       `观察 ${k} 次，区间 ${bounds}。按各计数的二项概率加权，重复覆盖率为 ${f(coverage*100,3)}%。`];
      });
  });

  window.TransformerLabs.register('math-roc', root => {
    mount(root, [["排序分数",["词面","总分","差值"]],["放行最高几档",0,4,1]],
      '横轴假阳性率，纵轴真正例率，均从 0 到 1。相同分数一起放行，橙点标当前阈值。', (j,k)=>{
       const s=X.map(([x,y])=>[x,x+y,x-y][j]),levels=[...new Set(s)].sort((a,b)=>b-a);
       let x=0,y=0,area=0;
       const points=[[78,158]];
       for(const l of levels){
         const dx=+ (s[0]===l)+ +(s[2]===l),dy=+ (s[1]===l)+ +(s[3]===l);
         area+=dx*(y+dy/2)/4;
         x+=dx;y+=dy;points.push([78+x*70,158-y*70]);
       }
       const i=Math.min(k,levels.length),p=points[i];
       return [path([[78,18],[78,158],[218,158]],ink)+line(78,158,218,18,ink,1,'4 3')+path(points)+dot(...p,red,6)+txt(68,174,0)+txt(218,174,1)+txt(63,23,1),
       `共 ${levels.length} 档，已放行 ${i} 档，${i?'分数 ≥ '+levels[i-1]:'未放行'}。假阳性率 ${(p[0]-78)/140}，真正例率 ${(158-p[1])/140}。并列各半分，曲线下面积 ${area}。`];
      });
  });
})();
