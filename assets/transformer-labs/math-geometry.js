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
    root.innerHTML = `<div class="math-geometry">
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

  const grid = join(9,i=>line(70+i*20,10,70+i*20,170,i===4?ink:'var(--line)',1)
    +line(70,10+i*20,230,10+i*20,i===4?ink:'var(--line)',1));
  function arrow(a,b,c=blue,x=0,y=0) {
    const u=150+20*a, v=90-20*b, angle=Math.atan2(y-b,a-x);
    if (Math.hypot(a-x,b-y)<1e-8) return dot(u,v,c);
    return line(150+20*x,90-20*y,u,v,c,3)
      + [-.5,.5].map(d=>line(u,v,u-7*Math.cos(angle+d),v-7*Math.sin(angle+d),c,2)).join('');
  }

  window.TransformerLabs.register('math-product', root => {
    mount(root, [["输入行",["A","B","C","D"]],["词面权重",-2,3,2]],
      '左侧行向量乘中间矩阵，每列各得一个分数。', (i,w)=>{
       const [x,y]=X[i], s=w*x+y, d=x-y;
       return [txt(48,44,'输入')+txt(148,22,'规则')+txt(250,44,'输出')
         +rect(12,70,70,36,ink,.08)+txt(47,94,`${x}　${y}`)+txt(95,94,'×')
         +join(2,j=>rect(109+j*42,44,38,88,j?red:blue,.16)+txt(128+j*42,76,j?1:w)+txt(128+j*42,114,j?-1:1))
         +txt(201,94,'=')+txt(231,94,s,blue)+txt(273,94,d,red)+txt(150,164,`第 ${names[i]} 行 · 1×2 乘 2×2`),
         `第一列 ${x}×(${w}) + ${y} = ${s}。第二列 ${x} − ${y} = ${d}，修改第一列不影响差值。`];
      });
  });

  window.TransformerLabs.register('math-projection', root => {
    mount(root, [["方向 (2,b) 的 b",-2,2,1,0.5],["基向量倍数",1,2,1]],
      '每格 1。长为 5 的箭头指向 C，另一根为基向量 v，橙点是垂足，虚线连接残差。', (b,k)=>{
       const d=k*(6+4*b), t=d/(k*k*(4+b*b)), x=2*k*t,y=b*k*t;
       const w=80/Math.max(2,Math.abs(b));
       return [grid+line(150-2*w,90+w*b,150+2*w,90-w*b,red,1,'4 3')+arrow(2*k,b*k,ink)+arrow(3,4)+line(210,10,150+20*x,90-20*y,ink,2,'4 3')+dot(150+20*x,90-20*y,red,5),
       `C·v = ${d}，v·v = ${k*k*(4+b*b)}。系数 ${f(t)}，落点 (${f(x)}, ${f(y)})，残差平方 ${f(25-d*t)}。`];
      });
  });

  window.TransformerLabs.register('math-rank', root => {
    mount(root, [["第二行系数 b",-2,3,-1,0.5]],
      '横纵轴为两维输入，每格 1。固定第一行 [1,1]，第二行 [2,b]。', b=>{
       return [grid+line(110,10,230,130,blue,4)+line(170-30*b,10,170+30*b,130,red,2,'5 3')+dot(170,70,ink),
       `联立 x+y=2 与 2x+(${b})y=${2+b}。行列式 ${b-2}，${b===2?'秩 1，整条线都是解。':'秩 2，唯一解 (1,1)。'}`];
      });
  });

  window.TransformerLabs.register('math-basis', root => {
    mount(root, [["剪切量 s",-2,2,1,0.5],["纵向倍率 t",-3,3,2,0.5]],
      '每格 1。矩阵两行为 [1,s]、[0,t]，两箭头分别是它的列。', (s,t)=>{
       return [grid+path([[150,90],[170,90],[170+20*s,90-20*t],[150+20*s,90-20*t],[150,90]],blue,'var(--brand-soft)')+arrow(1,0)+arrow(s,t,red)+dot(170+20*s,90-20*t,ink),
       `(1,1) 映到 (${1+s}, ${t})。面积 ${Math.abs(t)}，${t===0?'压成线段':t<0?'朝向翻转':'朝向保持'}。`];
      });
  });

  window.TransformerLabs.register('math-pca', root => {
    mount(root, [["角度",-90,90,30]],
      '每格 1。四个样本已中心化，橙点是投影，连线是重建误差。', deg=>{
       const u=Math.cos(deg*Math.PI/180),v=Math.sin(deg*Math.PI/180);
       const p=Z.map(([x,y])=>x*u+y*v), e=sum(p.map(x=>x*x));
       return [grid+line(150-80*u,90+80*v,150+80*u,90-80*v,red)+join(4,i=>{
         const [x,y]=Z[i],a=150+20*p[i]*u,b=90-20*p[i]*v;
         return line(150+20*x,90-20*y,a,b)+dot(150+20*x,90-20*y)+dot(a,b,red,3);
       }),`投影坐标 ${p.map(x=>f(x,2)).join('、')}。保留平方和 ${f(e)} / 20，丢失 ${f(20-e)}。`];
      });
  });

  window.TransformerLabs.register('math-eigen', root => {
    mount(root, [["角度",-90,90,0]],
      '输入箭头画成 3u，橙箭头画成 Gu/5。G 的对角元为 10，另两项为 8。', deg=>{
       const x=Math.cos(deg*Math.PI/180),y=Math.sin(deg*Math.PI/180),a=10*x+8*y,b=8*x+10*y,d=x*b-y*a;
       return [grid+arrow(3*x,3*y)+arrow(a/5,b/5,red),
       `Gu = (${f(a)}, ${f(b)})。垂直分量 ${f(d)}，${Math.abs(d)<1e-8?`共线，特征值为 ${f(x*a+y*b)}`:'方向改变，试试 ±45°'}。`];
      });
  });

  window.TransformerLabs.register('math-svd', root => {
    mount(root, [["保留项",["仅第一项","仅第二项","完整两项","都舍弃"]]],
      '左为 Z，右为截断重建。橙底负值，底色深浅表示绝对值。', k=>{
       const big=k===0||k===2,small=k===1||k===2;
       const m=Z.map(([x,y])=>[1,-1].map(s=>(big?(x+y)/2:0)+(small?s*(x-y)/2:0)));
       return [txt(84,18,'原矩阵')+txt(216,18,'重建')+join(4,i=>txt(16,50+i*36,names[i])+join(4,j=>{
         const v=(j<2?Z:m)[i][j%2],x=35+50*j+(j>=2?32:0);
         return rect(x,28+i*36,47,33,v<0?red:blue,Math.abs(v)*.18)+txt(x+23,50+i*36,v);
       })),`σ₁²=18，σ₂²=2。重建误差平方 ${(big?0:18)+(small?0:2)}。重建的 C、D 差值分别为 ${small?'−1、1，保留了标签线索':'0、0，已无法区分'}。`];
      });
  });

  window.TransformerLabs.register('math-inverse', root => {
    mount(root, [["第二奇异值",0,2,1,0.05],["求解",["伪逆","截掉第二项"]]],
      '假设目标在两个左奇异方向上的坐标为 1 和 0.1，第一奇异值固定为 2。', (s,k)=>{
       const h=k||!s?0:.1/s;
       return [txt(150,22,'目标坐标 → 右奇异方向系数')+join(2,i=>{
         const y=65+68*i,v=i?h:.5;
         return txt(29,y,i?'0.1':'1')+txt(84,y,i?(k||!s?'舍弃':`÷${s}`):'÷2')+rect(120,y-16,66*v,21,i?red:blue)+txt(275,y,f(v,2));
       }),`系数长度 ${f(Math.hypot(.5,h))}，残差长度 ${f(.1-s*h)}。${!s?'零奇异值不能取倒数。':k?'牺牲拟合以隔离噪声。':`第二方向放大倍数 ${f(1/s)}。`}`];
      });
  });
})();
