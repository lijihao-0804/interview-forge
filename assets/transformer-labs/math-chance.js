(() => {
  'use strict';

  const ink = 'currentColor', blue = 'var(--brand)', red = 'var(--math-alt)';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const join = (n, fn) => list(n, fn).join('');
  const sum = a => a.reduce((s, x) => s + x, 0);
  const f = (x, n = 4) => String(+x.toFixed(n));
  const X = [[0,1],[1,0],[3,4],[4,3]];
  const Z = X.map(row => row.map(x => x - 2));
  const names = 'ABCD';
  const line = (x,y,u,v,c=ink,w=1.5,d='') =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" stroke-width="${w}" stroke-dasharray="${d || 'none'}"/>`;
  const dot = (x,y,c=blue,r=4) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
  const rect = (x,y,w,h,c=blue,o=1) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" opacity="${o}"/>`;
  const txt = (x,y,t,c=ink) => `<text x="${x}" y="${y}" fill="${c}" text-anchor="middle">${t}</text>`;
  const path = (points,c=blue,fill='none') =>
    `<polyline points="${points.join(' ')}" fill="${fill}" stroke="${c}" stroke-width="2"/>`;
  function mount(root, fields, caption, draw) {
    root.innerHTML = `<div class="math-chance">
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

  window.TransformerLabs.register('math-pairs', root => {
    mount(root, [["抽法",["不放回","放回"]],["点击数",["两次","一次","零次"]]],
      '行是首抽，列是次抽。叉号排除，橙底命中。B、D 表示点击。', (k,j)=>{
       let n=0,h=0;
       const cells=join(16,i=>{
         const a=i>>2,b=i%4,x=62+45*b,y=6+43*a,ok=k||a!==b,hit=ok&&a%2+b%2===2-j;
         if(ok)n++;
         if(hit)h++;
         return rect(x,y,41,39,hit?red:ink,hit?.36:.06)+txt(x+20,y+25,ok?names[a]+names[b]:'×');
       });
       return [cells,`等可能的有序对有 ${n} 个，命中 ${h} 个，概率 ${h}/${n} = ${f(h/n)}。`];
      });
  });

  window.TransformerLabs.register('math-bayes', root => {
    mount(root, [["先验点击率（%）",0,100,50],["未点击者命中率（%）",5,100,50,5]],
      '假设点击者必命中 M。上条是总体质量，下条只保留命中者并重新归一，橙色为未点击。', (p,q)=>{
       const a=p/100,b=(1-a)*q/100,t=a+b;
       return [txt(150,24,'点击 · 未点命中 · 未点未命中')+rect(15,39,270*a,32)+rect(15+270*a,39,270*b,32,red)+rect(15+270*t,39,270*(1-t),32,ink,.14)
       +line(15+270*t,71,285,124,ink,1,'3 3')+txt(150,109,'命中组内')+rect(15,124,270*a/t,32)+rect(15+270*a/t,124,270*b/t,32,red),
       `P(M) = ${f(a)} + ${f(b)} = ${f(t)}。P(Y | M) = ${f(a/t)}。${a?'反向条件 P(M | Y) = 1。':'点击组为空，反向条件概率无定义。'}`];
      });
  });

  window.TransformerLabs.register('math-independent', root => {
    mount(root, [["检验",["点击与高分","点击与异或","高分与异或","三者同时"]]],
      '四行等权。异或指点击和高分恰有一个成立。着色列参与检验，橙点标出交集。', k=>{
       const cols=[[0,1],[0,2],[1,2],[0,1,2]][k],p=.5**cols.length;
       let n=0;
       const fig=join(3,j=>rect(59+70*j,5,64,172,blue,cols.includes(j)?.16:.02)+txt(91+70*j,26,['点击','高分','异或'][j]))
       +join(4,i=>{
         const v=[i%2,i>>1,(i%2)^(i>>1)],ok=cols.every(c=>v[c]),y=56+i*36;
         if(ok)n++;
         return txt(28,y,names[i])+join(3,j=>txt(91+70*j,y,v[j]))+(ok?dot(279,y-5,red):'');
       });
       return [fig,`交集概率 ${n/4}，边缘乘积 ${p}。${n/4===p?'这一对独立。':'三者不联合独立。'}`];
      });
  });

  window.TransformerLabs.register('math-moment', root => {
    mount(root, [["总分为 7 的概率（%）",0,100,50,5]],
      '假设总分只有 1 和 7。圆面积代表概率，三角支点标出期望。', q=>{
       const p=q/100,m=1+6*p,x=48+204*p;
       return [line(35,109,265,109,ink,3)+path([[x,110],[x-10,130],[x+10,130],[x,110]],red,red)+txt(x,155,f(m),red)
       +join(2,i=>{
         const r=35*Math.sqrt(i?p:1-p);
         return dot(48+204*i,108-r,i?red:blue,r)+txt(48+204*i,24,`分值 ${i?7:1}`);
       }),`E[S] = ${f(m)}，方差 36p(1−p) = ${f(36*p*(1-p))}。E[1/S] = ${f(1-p+p/7)}，1/E[S] = ${f(1/m)}。`];
      });
  });

  window.TransformerLabs.register('math-covariance', root => {
    mount(root, [["第二列系数 b",-1,1,1,0.1]],
      '四行等权。各行画出 A+bB 相对均值的偏差，橙段向左为负。', b=>{
       const v=2.5*(1+b*b)+4*b;
       return [line(150,6,150,174)+join(4,i=>{
         const d=Z[i][0]+b*Z[i][1],y=26+43*i;
         return txt(16,y+5,names[i])+line(150,y,150+24*d,y,d<0?red:blue,10)+txt(275,y+5,f(d));
       }),`两项方差合计 ${f(2.5*(1+b*b))}，协方差贡献 4b = ${f(4*b)}，总方差 ${f(v)}。配方得 2.5(b+0.8)²+0.9。`];
      });
  });

  window.TransformerLabs.register('math-split', root => {
    mount(root, [["分组",["词面至少 1","总分高低","差值正负","行号"]]],
      '四行等权。小点为标签，橙横线为组均值，竖线为残差。', k=>{
       const g=['0111','0011','0101','0123'][k];
       let e=0;
       const fig=join(4,i=>{
         const a=[...g].flatMap((v,j)=>v===g[i]?[j%2]:[]),p=sum(a)/a.length,x=56+64*i,y=132-96*p;
         e+=(p-i%2)**2/4;
         return line(x,y,x,132-96*(i%2))+line(x-20,y,x+20,y,red,5)+dot(x,132-96*(i%2),ink)+txt(x,165,names[i]+'组'+g[i]);
       });
       return [txt(15,41,1)+txt(15,137,0)+fig,`组内均方误差 ${f(e)}，组间方差 ${f(.25-e)}，合计 0.25。${k===3?'新编号没有现成组均值。':''}`];
      });
  });
})();
