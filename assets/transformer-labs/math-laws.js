(() => {
  'use strict';

  const ink = 'currentColor', blue = 'var(--brand)', red = 'var(--math-alt)';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const join = (n, fn) => list(n, fn).join('');
  const sum = a => a.reduce((s, x) => s + x, 0);
  const f = (x, n = 4) => String(+x.toFixed(n));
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
    root.innerHTML = `<div class="math-laws">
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

  window.TransformerLabs.register('math-binomial', root => {
    mount(root, [["每次点击率（%）",5,100,50,5],["记录方式",["四次内点击数","首次点击步数"]]],
      '独立同分布。柱高为概率，首次点击图的末柱合并所有超过四步的情形。', (q,k)=>{
       const p=q/100;
       const probs=list(5,i=>k?(1-p)**i*(i===4?1:p):bin(4,i,p));
       return [join(5,i=>{
         const x=34+58*i,h=118*probs[i];
         return rect(x-17,145-h,34,h,i===4?red:blue)+txt(x,136-h,f(probs[i],3))+txt(x,170,k?(i===4?'>4':i+1):i);
       }),k?`等待步数期望 ${f(1/p)}，四步后仍未点击的概率 ${f(probs[4])}。`:`点击数均值 ${f(4*p)}，方差 ${f(4*p*(1-p))}。恰好两次的概率为单条对应序列的 6 倍，即 ${f(probs[2])}。`];
      });
  });

  window.TransformerLabs.register('math-poisson', root => {
    mount(root, [["独立格数",["4","8","32","128","512"]],["窗口均数 λ",1,4,2]],
      '每格至多一次，发生概率 λ/m。每对左柱为二项，右橙柱为泊松，末组包含尾部。', (j,l)=>{
       const m=[4,8,32,128,512][j],p=l/m,b=list(8,i=>bin(m,i,p)),s=[Math.exp(-l)];
       for(let i=1;i<8;i++)s.push(s[i-1]*l/i);
       for(const v of [s,b])v.push(Math.max(0,1-sum(v)));
       const scale=130/Math.max(...s,...b);
       return [join(9,i=>{
         const x=22+32*i;
         return rect(x-12,149-scale*b[i],11,scale*b[i])+rect(x+1,149-scale*s[i],11,scale*s[i],red)+txt(x,170,i===8?'≥8':i);
       }),`零次概率 ${f(b[0],6)}，泊松为 ${f(s[0],6)}。方差从 ${f(l*(1-p))} 趋向 ${l}。`];
      });
  });

  window.TransformerLabs.register('math-wait', root => {
    mount(root, [["累计概率 U",0.025,0.975,0.875,0.025],["每分钟速率",1,4,2,0.5]],
      '齐次泊松过程。横轴为分钟，沿橙色折线从累计概率反查等待时间。', (u,r)=>{
       const w=-Math.log1p(-u)/r,x=24+63*w,y=156-134*u;
       return [axis(0,4)+line(24,22,24,156)+curve(t=>[24+252*t,22+134*Math.exp(-4*r*t)])+path([[24,y],[x,y],[x,156]],red)+dot(x,y,red)+txt(14,y+4,'U'),
       `W = −ln(1−${u})/${r} = ${f(w)} 分钟。均值 ${f(1/r)} 分钟，超过这次落点的概率 ${f(1-u)}。`];
      });
  });

  window.TransformerLabs.register('math-normal', root => {
    mount(root, [["标准差 σ",0.5,2,1,0.25],["半宽 a",0.5,3,1,0.5]],
      '零均值正态密度。阴影范围为 [−a,a]，概率用 1000 格中点积分近似。', (s,a)=>{
       const pdf=x=>Math.exp(-.5*(x/s)**2)/(s*Math.sqrt(2*Math.PI));
       const point=x=>[150+31.5*x,156-174*pdf(x)];
       const area=sum(list(1000,i=>pdf(-a+2*a*(i+.5)/1000)))*2*a/1000;
       return [axis(-4,4)+join(81,i=>{
         const [x,y]=point(a*(i/40-1));
         return line(x,y,x,156,'var(--brand-soft)',2);
       })+curve(t=>point(8*t-4))+[-a,a].map(x=>line(...point(x),150+31.5*x,156,red,2)).join('')+txt(150,175,0),
       `峰高 ${f(pdf(0))}，区间为均值两侧各 ${f(a/s)} 个标准差，概率约 ${f(area)}。全轴面积恒为 1。`];
      });
  });

  window.TransformerLabs.register('math-sampling', root => {
    mount(root, [["样本量",["4","16","64"]],["横轴",["点击率","标准化偏差"]]],
      '独立抽样，p=0.5。竖线为精确概率，标准化图叠加橙色正态近似（密度乘格距），仅画 ±4 内。', (j,k)=>{
       const n=4**(j+1),se=.5/Math.sqrt(n),h=2/Math.sqrt(n);
       let tail=0;
       const fig=join(n+1,i=>{
         const p=bin(n,i,.5),z=(i/n-.5)/se,x=k?150+31.5*z:24+252*i/n;
         if(Math.abs(i/n-.5)>=.25)tail+=p;
         return k&&Math.abs(z)>4?'':line(x,156,x,156-320*p,blue,3);
       });
       return [axis(k?-4:0,k?4:1)+txt(150,175,k?0:'0.5')+fig+(k?curve(t=>[24+252*t,156-320*h*Math.exp(-.5*(8*t-4)**2)/Math.sqrt(2*Math.PI)],red):''),
       `标准误 ${se}，样本率偏离 0.5 至少 0.25 的概率 ${f(tail,7)}。标准化后方差为 1。`];
      });
  });
})();
