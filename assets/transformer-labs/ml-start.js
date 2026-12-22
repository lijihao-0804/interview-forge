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

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-start');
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

  window.TransformerLabs.register('ml-split', root => {
    lab(root,[['训练占比 %',70,40,75,5],['验证占比 %',15,5,20,5],['故障率 %',1,1,10]],
      '假设按类别分层，每格 500 条，各集合故障率相同。测试集只用于最终评估。',(a,b,p)=>{
        const parts = [a,b,100-a-b], colors = [blue,green,orange];
        let g = seq(20,i=>rect(6+i%10*29,6+Math.floor(i/10)*23,26,20,colors[i<a/5?0:i<(a+b)/5?1:2])).join('');
        parts.forEach((n,i)=>{
          const y=74+i*31;
          g+=rect(6,y-11,11,11,colors[i])+label(24,y,['训练','验证','测试'][i],ink,'start')+
            label(151,y,n*100+' 条',ink,'end')+label(294,y,n*p+' 次故障',ink,'end');
        });
        return [g,`留出 ${parts[2]}% 做测试。少检出 1 次故障，测试召回率就下降 ${fmt(100/(parts[2]*p))} 个百分点。`,150];
      });
  });

  window.TransformerLabs.register('ml-fit', root => {
    lab(root,[['次数',1,['0 · 常数','1 · 直线','2 · 二次','10 · 十次']],['噪声强度',0.5,0,1,0.1]],
      '虚线是无噪声规律 y = 2x + 1，实线拟合 11 个实心训练点。空心点仅验证，坐标随预测范围调整。',(choice,s)=>{
        const degree=[0,1,2,10][choice];
        const xs=seq(11,i=>(i-5)/5), valid=seq(10,i=>(i-4.5)/5);
        const truth=x=>2*x+1;
        const ys=xs.map((x,i)=>truth(x)+s*[0.2,-0.5,0.8,-0.7,0.4,-0.9,0.6,-0.2,0.5,-0.6,0.1][i]);
        const test=valid.map((x,i)=>truth(x)+s*Math.sin(i*3.8));
        // Orthogonal polynomials on this symmetric grid, via a three-term recurrence.
        const terms=[];
        let prev=xs.map(()=>0), current=xs.map(()=>1), norm=1;
        for(let k=0;k<=degree;k++){
          const size=sum(current.map(v=>v*v)), ratio=size/norm;
          const coef=sum(current.map((v,i)=>v*ys[i]))/size;
          terms.push({coef,ratio});
          const next=xs.map((x,i)=>x*current[i]-ratio*prev[i]);
          prev=current;
          current=next;
          norm=size;
        }
        function predict(x){
          let a=0,b=1,y=0;
          for(const {coef,ratio} of terms){
            y+=coef*b;
            [a,b]=[b,x*b-ratio*a];
          }
          return y;
        }
        const mse=(a,b)=>mean(a.map((x,i)=>(predict(x)-b[i])**2));
        const extent=Math.max(3,...seq(121,i=>Math.abs(predict(i/60-1)-1)));
        const X=x=>150+x*131,Y=y=>80-(y-1)*68/extent;
        let g=line(19,80,281,80)+line(150,9,150,151)+line(19,Y(-1),281,Y(3),gray,2,'4 3');
        g+=plot(t=>[X(2*t-1),Y(predict(2*t-1))]);
        xs.forEach((x,i)=>g+=dot(X(x),Y(ys[i]),blue,3));
        valid.forEach((x,i)=>g+=dot(X(x),Y(test[i]),orange,3,'none'));
        g+=label(19,169,'−1')+label(150,169,'x = 0')+label(281,169,'1');
        return [g,`训练 MSE ${fmt(mse(xs,ys),4)}，验证 MSE ${fmt(mse(valid,test),4)}。${degree===10&&s?'十次曲线穿过所有训练点，点与点之间却出现了摆动。':'比较同一噪声下的验证误差来选次数。'}`];
      });
  });

  window.TransformerLabs.register('ml-angle', root => {
    lab(root,[['夹角 °',45,-180,180,5],['B 的长度',3,0.5,4,0.5]],
      '固定 A = (2, 0)，r 为 B 的长度，θ 为夹角。绿色虚线把 B 投影到水平轴，橙色虚线连接两个端点。',(a,r)=>{
        const t=a*Math.PI/180,x=r*Math.cos(t),y=r*Math.sin(t);
        const u=150+22*x,v=100-22*y;
        const g=line(32,100,268,100)+line(150,9,150,191)+
          line(u,v,u,100,green,2,'3 3')+line(u,v,194,100,orange,2,'4 3')+
          line(150,100,u,v,green,3)+line(150,100,194,100,blue,2)+
          dot(194,100,blue,5,'none')+dot(u,v,green,3)+label(194,v>100?82:121,'A',blue)+
          label(u+12,v+(v<25||v>100&&v<177?16:-8),'B',green);
        return [g,`点积 2r cos θ ≈ ${fmt(2*x,3)}，余弦 ${fmt(Math.cos(t),3)}，欧氏距离 ${fmt(Math.hypot(x-2,y),3)}。`,202];
      });
  });

  window.TransformerLabs.register('ml-bayes', root => {
    lab(root,[['故障率 %',1,1,30],['正常时误报率 %',5,0,20]],
      '一万次观测，故障时有 99% 会报警。上下两行分别以全部观测、全部报警为分母。',(p,f)=>{
        const hits=p*99,falsePos=(100-p)*f,post=hits/(hits+falsePos);
        const row=(y,q,a,b)=>label(6,y,a,ink,'start')+label(294,y,b,ink,'end')+
          rect(6,y+10,288,19,grid)+rect(6,y+10,288*q,19,blue);
        return [row(18,p/100,'故障 '+p*100,'正常 '+(100-p)*100)+
          row(82,post,'真报警 '+hits,'误报警 '+falsePos),
          `P(故障 | 报警) = ${hits} / ${hits+falsePos} ≈ ${pct(post)}。${falsePos>hits?'正常样本基数大，误报比真报警还多。':'真报警至少占一半。'}`,123];
      });
  });

  window.TransformerLabs.register('ml-coin', root => {
    lab(root,[['正面次数',8,0,10],['候选 p',0.6,0,1,0.01]],
      '十次独立抛掷，指定顺序。纵轴为似然除以峰值，绿色为最大似然点。',(k,p)=>{
        const L=q=>q**k*(1-q)**(10-k),best=k/10;
        const X=q=>18+264*q,Y=q=>140-116*L(q)/L(best);
        const g=line(18,140,282,140)+plot(q=>[X(q),Y(q)])+
          line(X(p),140,X(p),Y(p),orange,2)+dot(X(best),24,green,6,'none')+dot(X(p),Y(p),orange)+
          label(18,161,'0')+label(150,161,'p')+label(282,161,'1');
        return [g,`L(p) = p^${k} × (1−p)^${10-k} ≈ ${+L(p).toPrecision(5)}。峰顶 p = ${best}，当前达到峰值的 ${pct(L(p)/L(best))}。`,170];
      });
  });
})();
