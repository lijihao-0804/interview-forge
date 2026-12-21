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

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-linear');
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

  window.TransformerLabs.register('ml-line', root => {
    lab(root,[['斜率 w',5,2,8,0.1],['截距 b',50,40,60,0.5]],
      '实线是你的预测，橙线是残差，绿色虚线是最小二乘解。横轴为学习小时数，纵轴为成绩。',(w,b)=>{
        const scores=[53,61,63,72,76,81],xs=seq(6,i=>i+1);
        const slope=sum(xs.map((x,i)=>(x-3.5)*scores[i]))/sum(xs.map(x=>(x-3.5)**2));
        const intercept=mean(scores)-3.5*slope;
        const mse=(a,c)=>mean(xs.map((x,i)=>(scores[i]-a*x-c)**2));
        const X=x=>36+49*(x-1),Y=y=>151-2*(y-40);
        let g='';
        for(const y of [40,60,80,100]) g+=line(36,Y(y),281,Y(y))+label(28,Y(y)+4,y,gray,'end');
        g+=line(36,Y(w+b),281,Y(6*w+b),blue,2)+line(36,Y(slope+intercept),281,Y(6*slope+intercept),green,2,'5 4');
        xs.forEach((x,i)=>{
          const y=Y(scores[i]);
          g+=line(X(x),y,X(x),Y(w*x+b),orange,3)+dot(X(x),y,ink,3)+label(X(x),170,x);
        });
        return [g,`当前 MSE ${fmt(mse(w,b),3)}。最小值 ${fmt(mse(slope,intercept),3)}，对应 w ≈ ${fmt(slope,3)}、b ≈ ${fmt(intercept,3)}。`];
      });
  });

  window.TransformerLabs.register('ml-penalty', root => {
    lab(root,[['正则强度 λ',2,0,20,0.5]],
      '假设特征已中心化且 XᵀX/n = I。每组从上到下为无惩罚、L1、L2 解，目标为 MSE 加相应惩罚。',l=>{
        const w=[10,-8,2,0.5];
        const l1=w.map(v=>Math.sign(v)*Math.max(0,Math.abs(v)-l/2));
        const l2=w.map(v=>v/(1+l));
        let g=label(45,15,'原权重',gray)+label(148,15,'Lasso',orange)+label(247,15,'Ridge',blue)+line(137,24,137,184);
        w.forEach((v,i)=>{
          const y=28+40*i;
          [v,l1[i],l2[i]].forEach((a,j)=>{
            g+=rect(137+Math.min(0,a*9),y+j*10,Math.abs(a)*9,7,[gray,orange,blue][j]);
          });
          g+=label(4,y+17,v,ink,'start')+label(297,y+9,fmt(l1[i]),orange,'end')+label(297,y+27,fmt(l2[i]),blue,'end');
        });
        return [g,`Lasso 将绝对值减去 λ/2，最低到 0，已有 ${l1.filter(v=>!v).length} 项归零。Ridge 将原权重除以 ${1+l}。`,191];
      });
  });

  window.TransformerLabs.register('ml-boundary', root => {
    lab(root,[['偏置 b',-3,-5,-1,0.25],['报警阈值',0.5,0.1,0.9,0.05],['丢包率 %',20,0,40]],
      '横轴 RTT 0–400 ms，纵轴丢包率 0–40%。z = RTT/100 + 丢包百分点/10 + b。阴影为报警区，点固定在 200 ms。',(b,t,r)=>{
        const cut=Math.log(t/(1-t))-b,p=1/(1+Math.exp(-(2+r/10+b)));
        const X=x=>35+61*x,Y=y=>150-34*y;
        const a=Math.max(0,cut-4),c=Math.min(4,cut);
        let g=rect(35,14,244,136,grid,0.25);
        if(cut<=0) g+=rect(35,14,244,136,orange,0.25);
        else if(cut<8) {
          const poly=[[a,cut-a],[c,cut-c],[4,Math.max(0,cut-4)],[4,4],[a,4]];
          g+=`<polygon points="${poly.map(([x,y])=>[X(x),Y(y)]).join(' ')}" fill="${orange}" opacity=".25"/>`+
            line(X(a),Y(cut-a),X(c),Y(cut-c),orange,2);
        }
        for(const k of [0,2,4]) g+=label(X(k),171,k*100)+label(31,Y(k)+4,k*10+'%',gray,'end');
        g+=line(X(2),150,X(2),Y(r/10),blue,1,'3 3')+dot(X(2),Y(r/10),blue,5);
        return [g,`预测故障概率 ${pct(p)}，${p+1e-12>=t?'报警':'不报警'}。边界满足 z = logit(阈值) ≈ ${fmt(Math.log(t/(1-t)))}。`];
      });
  });
})();
