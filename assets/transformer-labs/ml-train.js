(() => {
  'use strict';
  const blue = 'var(--brand)', green = 'var(--success)', orange = 'var(--warning)';
  const ink = 'var(--text)', gray = 'var(--muted)', grid = 'var(--line)';
  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((s,v) => s+v,0);
  const mean = a => sum(a)/a.length;
  const fmt = (v,d=2) => String(+v.toFixed(d));
  const pct = v => fmt(100*v,2)+'%';
  const line = (x,y,u,v,c=grid,w=1,dash='') =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" stroke-width="${w}" stroke-dasharray="${dash||'none'}"/>`;
  const rect = (x,y,w,h,c,alpha=1) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="2" fill="${c}" opacity="${alpha}"/>`;
  const dot = (x,y,c=blue,r=4,fill=c) =>
    `<circle cx="${x}" cy="${y}" r="${r}" stroke="${c}" stroke-width="1.6" fill="${fill}"/>`;
  const label = (x,y,s,c=ink,align='middle') =>
    `<text x="${x}" y="${y}" fill="${c}" text-anchor="${align}">${s}</text>`;
  const curve = (points,c=blue,w=2) =>
    `<polyline fill="none" stroke="${c}" stroke-width="${w}" stroke-linejoin="round" points="${points.join(' ')}"/>`;
  const plot = (f,c=blue) => curve(seq(121,i=>f(i/120)),c);
  const bar = (y,name,p,c,value) => label(2,y+11,name,ink,'start')+
    rect(74,y,145,12,grid)+rect(74,y,145*p,12,c)+label(295,y+11,value,ink,'end');

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-train');
    root.innerHTML = fields.map(([name,v,a,b,step=1]) => {
      const control = Array.isArray(a)
        ? `<select>${a.map((s,i)=>`<option value="${i}" ${i===v?'selected':''}>${s}</option>`).join('')}</select>`
        : `<span class="tl-num"></span><input type="range" aria-label="${name}" value="${v}" min="${a}" max="${b}" step="${step}">`;
      return `<label class="tl-controls">${name}${control}</label>`;
    }).join('') + `<div class="tl-note">${note}</div>
      <svg viewBox="0 0 300 180" role="img"></svg>
      <div class="tl-result" aria-live="polite"></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    const svg = root.querySelector('svg');
    function refresh() {
      const [graph,result,height=180] = draw(...inputs.map(el=>{
        const out = el.parentElement.querySelector('.tl-num');
        if(out) out.textContent = el.value;
        return Number(el.value);
      }));
      svg.setAttribute('viewBox','0 0 300 '+height);
      svg.setAttribute('aria-label',note+' '+result);
      svg.innerHTML = graph;
      root.querySelector('.tl-result').textContent = result;
    }
    inputs.forEach(el=>el.addEventListener('input', refresh));
    refresh();
  }

  window.TransformerLabs.register('ml-robust', root => {
    lab(root,[['第三个预测',12,10,100,0.1],['Huber δ',1.5,0.1,3,0.1]],
      '真实值为 2.1、4.8、10，前两个预测固定为 2、5。橙色是第三项在总损失中的占比，右侧为均值。下图比较单项斜率，纵轴用 ln(1 + 斜率) 压缩。',(v,d)=>{
        const errors=[0.1,0.2,v-10];
        let g='';
        [x=>x*x,x=>x,x=>x<=d?x*x/2:d*(x-d/2)].forEach((loss,i)=>{
          const a=errors.map(loss),y=12+i*43;
          g+=bar(y,['MSE','MAE','Huber'][i],a[2]/sum(a),orange,fmt(mean(a),3));
        });
        const X=x=>14+222*x/90, Y=y=>222-16*Math.log1p(y);
        const slopes=[x=>2*x,()=>1,x=>Math.min(d,x)];
        g+=line(14,222,236,222)+label(14,239,'0')+label(125,239,'第三项误差')+label(236,239,'90');
        slopes.forEach((f,i)=>{
          const color=[blue,gray,green][i];
          g+=plot(t=>[X(90*t),Y(f(90*t))],color)+dot(X(v-10),Y(f(v-10)),color,3);
          g+=label(249,149+i*27,['MSE','MAE','Huber'][i],color,'start');
        });
        g+=line(X(v-10),132,X(v-10),222,ink,1,'3 4');
        return [g,`第三项误差 ${fmt(v-10)}。MSE 的单项斜率是 ${fmt(2*(v-10))}，Huber 的单项斜率是 ${fmt(Math.min(d,v-10))}，上限为 δ。MAE 在误差为零时不可导，图中取右导数。`,248];
      });
  });

  window.TransformerLabs.register('ml-softmax', root => {
    const names=['正常','拥塞','故障'];
    lab(root,[['故障 logit',0.1,-4,6,0.1],['真实类别',2,names]],
      '正常、拥塞得分固定为 2、1。绿色为真实类，按自然对数计算单样本交叉熵。',(z,y)=>{
        const e=[2,1,z].map(Math.exp),p=e.map(v=>v/sum(e));
        const g=p.map((v,i)=>bar(12+39*i,names[i],v,i===y?green:blue,pct(v))).join('');
        return [g,`交叉熵 −ln P(${names[y]}) ≈ ${fmt(-Math.log(p[y]),4)}。故障分数的梯度为 ${fmt(p[2]-Number(y===2),4)}，梯度下降会${y===2?'提高':'降低'}这个分数。`,117];
      });
  });

  window.TransformerLabs.register('ml-descent', root => {
    lab(root,[['学习率 η',0.1,0,1.1,0.05],['更新次数',3,0,30]],
      '从 w = 0 出发，L = (w − 3)²。连线按更新顺序连接各点，橙点为当前值，范围随轨迹变化。',(eta,n)=>{
        const path=[0];
        for(let i=0;i<n;i++) path.push(path[i]-eta*2*(path[i]-3));
        const w=path[n],r=Math.max(...path.map(v=>Math.abs(v-3)));
        const pt=v=>[150+116*(v-3)/r,146-125*((v-3)/r)**2];
        let g=plot(t=>pt(3+r*(2*t-1)),gray)+curve(path.map(pt))+
          label(34,167,fmt(3-r,1))+label(150,167,'w = 3')+label(266,167,fmt(3+r,1));
        path.forEach(v=>g+=dot(...pt(v),blue,2));
        g+=dot(...pt(w),orange,5);
        return [g,`w ≈ ${fmt(w,4)}，梯度 ${fmt(2*(w-3),4)}，损失 ${fmt((w-3)**2,6)}。每步到 3 的距离乘以 ${fmt(Math.abs(1-2*eta))}。`];
      });
  });

  window.TransformerLabs.register('ml-chain', root => {
    lab(root,[['第一层 w₁',3,1,5,0.5],['第二层 w₂',4,0,6,0.5]],
      'x = 2，目标为 20。条形从零线向右为正、向左为负，三行共用尺度。',(a,b)=>{
        const h=2*a,p=h*b,d=2*(p-20),grads=[d,d*h,d*b*2];
        const scale=84/Math.max(1,...grads.map(Math.abs));
        let g=label(150,19,`h = ${h} → 预测 ${p} → 损失 ${(p-20)**2}`)+line(150,33,150,145,gray);
        grads.forEach((v,i)=>{
          const y=43+i*40;
          g+=label(3,y+12,['∂L/∂ŷ','∂L/∂w₂','∂L/∂w₁'][i],ink,'start')+
            rect(150+Math.min(0,v*scale),y,Math.abs(v*scale),13,v<0?orange:blue)+label(296,y+12,v,ink,'end');
        });
        return [g,`上游梯度 2 × (${p} − 20) = ${d}。w₂ 梯度为 ${d} × ${h} = ${d*h}，w₁ 梯度为 ${d} × ${b} × 2 = ${d*b*2}。`,153];
      });
  });
})();
