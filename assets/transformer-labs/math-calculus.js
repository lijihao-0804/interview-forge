(() => {
  'use strict';

  const ink = 'currentColor', blue = 'var(--brand)', red = 'var(--math-alt)';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const join = (n, fn) => list(n, fn).join('');
  const sum = a => a.reduce((s, x) => s + x, 0);
  const f = (x, n = 4) => String(+x.toFixed(n));
  const X = [[0,1],[1,0],[3,4],[4,3]];
  const Z = X.map(row => row.map(x => x - 2));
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
  function mount(root, fields, caption, draw) {
    root.innerHTML = `<div class="math-calculus">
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

  window.TransformerLabs.register('math-tangent', root => {
    mount(root, [["残差 r",-2,1,-1,0.25],["试探量 h",0.05,2,1,0.05]],
      '横轴为残差，纵轴为半平方损失。两点分别在 r 和 r+h。', (r,h)=>{
       const x=150+42*r,y=156-15*r*r,m=r+h/2;
       return [axis(-3,3)+line(150,10,150,156)+curve(t=>[24+252*t,156-15*(6*t-3)**2])
       +line(x-21,y+15*r,x+42,y-30*r,ink,2,'4 3')+line(x-21,y+15*m,x+42*h,y-30*m*h,red,3)+dot(x,y)+dot(x+42*h,y-30*m*h,red),
       `割线斜率 ${f(m)}，切线斜率 ${r}。多出的 h/2 = ${f(h/2)} 是曲率带来的误差。`];
      });
  });

  window.TransformerLabs.register('math-chain', root => {
    mount(root, [["样本",["D","C","B","A"]],["第二权重",-1,1,0,0.1]],
      '第一权重为零。上排从左向右算预测和单行损失，下排从右向左乘局部导数。', (j,w)=>{
       const i=3-j,x=Z[i][1],p=x*w,r=p-(i%2-.5);
       return [join(3,k=>txt(50+100*k,25,['权重','预测','损失'][k])+txt(50+100*k,58,[w,f(p),f(r*r/2)][k])+txt(50+100*k,150,[f(x*r),f(r),1][k],red))
       +join(2,k=>txt(100+100*k,58,'→')+txt(100+100*k,109,`×(${k?f(r):x})`)+txt(100+100*k,150,'←',red)),
       `目标 ${i%2-.5}，残差 ${f(r)}。单行导数 ${f(x*r)}，计入四行平均后贡献 ${f(x*r/4)}。`];
      });
  });

  window.TransformerLabs.register('math-backward', root => {
    mount(root, [["输入列",["第一列","第二列"]],["输出列",["第一列","第二列"]],["归约",["按行平均","按元素平均"]]],
      '两列目标为 t 和 −t，初始权重和偏置均为零。左表为 Z 的一列与上游梯度一列，右侧标出选中的权重梯度。', (j,k,m)=>{
       const scale=m?8:4;
       const upstream=i=>(.5-i%2)*(k?-1:1)/scale;
       const g=sum(Z.map((row,i)=>row[j]*upstream(i)));
       return [txt(28,22,'输入')+txt(104,22,'上游')+txt(224,22,'权重梯度')
       +join(4,i=>txt(28,52+i*36,Z[i][j])+txt(58,52+i*36,'×')+txt(104,52+i*36,upstream(i)))
       +join(4,i=>{
         const x=155+70*(i%2),y=40+55*(i>>1);
         return rect(x,y,68,52,i===2*j+k?red:blue,i===2*j+k?.42:.08)+txt(x+34,y+32,(i%3?1:-1)*2/scale);
       }),`四项依次为 ${Z.map((row,i)=>f(row[j]*upstream(i))).join('、')}，相加得 ${g}。偏置梯度直接累加上游列，结果为 0。`];
      });
  });

  window.TransformerLabs.register('math-gradient', root => {
    mount(root, [["方向",["和轴","差轴","第一坐标","第二坐标"]],["提交梯度",["全零","解析梯度"]]],
      '起点 h=0。椭圆是等损失线，中心为最优点。橙线段为 ±0.2u，主题色短线指向提交梯度方向，长度放大两倍。', (i,k)=>{
       const [a,b]=[[1,1],[1,-1],[1,0],[0,1]][i];
       const loss=t=>sum(Z.map(([x,y],j)=>(t*(x*a+y*b)-(j%2-.5))**2))/8;
       const d=(loss(.2)-loss(-.2))/.4,g=k?(b-a)/4:0;
       return [join(3,j=>`<ellipse cx="180" cy="120" rx="${(j+1)*Math.SQRT2*5}" ry="${(j+1)*Math.SQRT2*15}" transform="rotate(-45 180 120)" fill="none" stroke="${blue}"/>`)
       +line(150-12*a,90+12*b,150+12*a,90-12*b,red,3)+dot(150,90,ink)+dot(150+12*a,90-12*b,red)+dot(180,120)+line(150,90,150-30*k,90-30*k,blue,3)+dot(150-30*k,90-30*k,blue,3),
       `u=(${a},${b})。中心差分 (${f(loss(.2))} − ${f(loss(-.2))})/0.4 = ${f(d)}，提交值 g·u=${g}。${Math.abs(d-g)>1e-8?'发现错误。':k?'此方向通过。':'此方向看不出错误。'}`];
      });
  });

  window.TransformerLabs.register('math-descent', root => {
    mount(root, [["学习率",0,1,0.4,0.01],["初值",["零","同加 0.001"]],["步数",1,12,10]],
      '全量二次损失。纵轴是损失的十进对数，刻度随范围调整，虚线标出初始值。', (eta,k,n)=>{
       const a=1-4.5*eta,b=1-.5*eta;
       const L=i=>4.5*(.001*k*a**i)**2+.125*b**(2*i);
       const logs=list(n+1,i=>Math.log10(L(i))),lo=Math.floor(Math.min(...logs))-1,hi=Math.ceil(Math.max(...logs));
       const points=logs.map((v,i)=>[48+226*i/n,150-130*(v-lo)/(hi-lo)]);
       return [line(48,points[0][1],276,points[0][1],ink,1,'3 3')+txt(21,25,hi)+txt(21,155,lo)+txt(48,176,0)+txt(269,176,n+'步')+path(points)+points.map(p=>dot(...p,red,3)).join(''),
       `和轴倍率 ${f(a)}，差轴倍率 ${f(b)}。初始 ${f(L(0),7)}，首步 ${f(L(1),7)}，第 ${n} 步 ${+L(n).toPrecision(6)}。${Math.abs(a)>1?k?'和轴误差放大。':'零初值掩盖了和轴不稳定。':eta?'两轴均收缩。':'参数不动。'}`];
      });
  });

  window.TransformerLabs.register('math-momentum', root => {
    mount(root, [["衰减 β",0,0.95,0.9,0.05],["次序",["先 A 后 B","先 B 后 A"]]],
      '固定在零参数处，初始动量为零。每轴第一段是历史留存，橙段是本次增量。', (b,k)=>{
       const g=[[-1,-.5],[.5,1]],m=g[k].map(v=>v*(1-b)),v=m.map((x,i)=>b*x+(1-b)*g[1-k][i]);
       return [line(150,14,150,164)+join(2,i=>{
         const y=48+82*i,x=150+120*b*m[i];
         return txt(150,y-20,`坐标 ${i+1}`)+line(150,y,x,y,blue,9)+line(x,y+10,150+120*v[i],y+10,red,8)+dot(150+120*v[i],y+10,ink);
       }),`第一步 (${m.map(x=>f(x))})，第二步 (${v.map(x=>f(x))})。第一条梯度的最终权重为 β(1−β)=${f(b*(1-b))}。`];
      });
  });
})();
