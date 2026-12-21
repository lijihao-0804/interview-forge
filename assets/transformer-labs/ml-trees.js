(() => {
  'use strict';
  const blue = 'var(--brand)', green = 'var(--success)', orange = 'var(--warning)';
  const ink = 'var(--text)', gray = 'var(--muted)', grid = 'var(--line)';
  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((s,v) => s+v,0);
  const mean = a => sum(a)/a.length;
  const fmt = (v,d=2) => String(+v.toFixed(d));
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

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-trees');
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

  window.TransformerLabs.register('ml-neighbors', root => {
    lab(root,[['K',5,1,7,2],['重量偏移',0,-0.35,0.35,0.01]],
      '横轴重量，纵轴颜色深度，均已缩放。圆为苹果，叉为橘子。菱形是新样本，连线指向入选邻居。',(k,x)=>{
        const points=[[0.12,2.5,1],[0.18,3.4,1],[0.23,0.8,0],[0.25,4.4,1],[0.31,-0.5,0],[0.36,0.1,0],[0.39,2.95,1]];
        const near=points.map(([r,a,apple])=>{
          const u=r*Math.cos(a),v=r*Math.sin(a);
          return {u:150+243*u,v:94-243*v,apple,d:Math.hypot(u-x,v)};
        }).sort((a,b)=>a.d-b.d);
        const X=150+243*x,votes=sum(near.slice(0,k).map(p=>p.apple));
        let g=line(25,8,25,173,gray)+line(25,173,282,173,gray);
        near.slice(0,k).forEach(p=>g+=line(X,94,p.u,p.v,gray,1.5,'4 3'));
        near.forEach(({u,v,apple})=>g+=apple?dot(u,v,green,5,'var(--panel)'):
          line(u-5,v-5,u+5,v+5,orange,3)+line(u-5,v+5,u+5,v-5,orange,3));
        g+=curve([[X,87],[X+7,94],[X,101],[X-7,94],[X,87]],blue,3);
        return [g,`苹果 ${votes} 票，橘子 ${k-votes} 票，判为${votes>k/2?'苹果':'橘子'}。近邻距离为 ${near.slice(0,k).map(p=>fmt(p.d,3)).join('、')}。`,184];
      });
  });

  window.TransformerLabs.register('ml-margin', root => {
    lab(root,[['水平偏移',0.5,-2,2,0.1],['倾角 °',0,-30,30,1]],
      '等比例坐标。圆在左、方块在右才分对。虚线是两侧等距的间隔线，外圈标出限制间隔的点。',(b,a)=>{
        const pts=[[-3,-1],[-2,1.6],[-1,-1],[-1,1],[1,1],[1,-1],[2.6,0],[3,1.9]];
        const t=Math.tan(a*Math.PI/180),norm=Math.hypot(1,t);
        const d=pts.map(([x,y])=>Math.sign(x)*(x-b-y*t)/norm);
        const m=Math.min(...d),X=x=>150+31*x,Y=y=>91-31*y;
        const edge=(v,c,dash)=>line(X(b+v-2.6*t),Y(-2.6),X(b+v+2.6*t),Y(2.6),c,2,dash);
        let g=edge(0,ink,'');
        if(m>0) g+=edge(m*norm,gray,'4 4')+edge(-m*norm,gray,'4 4');
        pts.forEach(([x,y],i)=>{
          g+=x<0?dot(X(x),Y(y),blue,4):rect(X(x)-5,Y(y)-5,10,10,orange);
          if(Math.abs(d[i]-m)<1e-8) g+=dot(X(x),Y(y),ink,9,'none');
        });
        return [g,m>0?`最近距离 ${fmt(m,3)}，间隔带全宽 ${fmt(2*m,3)}。${m===1?'达到最大间隔，两侧圈出的点是支持向量。':'试着让两侧最近的点离边界一样远。'}`:
          `有 ${d.filter(v=>v<=0).length} 个点越界或压线，当前不能严格分开两类。`,184];
      });
  });

  window.TransformerLabs.register('ml-split-tree', root => {
    lab(root,[['切分点 %',20,10,30,5],['标签',0,['原始样本','翻转第三个标签']]],
      '圆为正常，方块为故障。虚线左侧进入左叶。下方柱高是各候选点的基尼下降量，满高表示 0.5。',(t,flip)=>{
        const y=[0,0,flip,1,1,1],k=t/5-1;
        const gini=a=>2*mean(a)*(1-mean(a));
        const gain=i=>gini(y)-(i*gini(y.slice(0,i))+(6-i)*gini(y.slice(i)))/6;
        const X=i=>18+44*i;
        let g=line(X(k),4,X(k),53,ink,2,'3 3');
        y.forEach((v,i)=>{
          const x=X(i+0.5);
          g+=(v?rect(x-6,10,12,12,orange):dot(x,16,blue,5))+label(x,43,7.5+i*5);
        });
        for(let i=1;i<6;i++){
          const h=154*gain(i);
          g+=rect(X(i)-13,143-h,26,h,i===k?blue:grid)+label(X(i),163,(i+1)*5+'%');
        }
        const best=seq(5,i=>i+1).sort((a,b)=>gain(b)-gain(a))[0];
        return [g,`左右叶基尼分别为 ${fmt(gini(y.slice(0,k)),3)}、${fmt(gini(y.slice(k)),3)}。加权下降 ${fmt(gain(k),3)}，最佳切分为 ${best*5+5}%。`,173];
      });
  });

  window.TransformerLabs.register('ml-boost', root => {
    lab(root,[['提升轮数',1,0,8],['学习率',0.8,0.1,1,0.1]],
      '平方损失。假设每棵树有三个叶子，能拟合全部残差。空心圆为真实值，实心点为预测，橙线为剩余误差。',(n,rate)=>{
        const X=v=>51+(v-100)*1.11;
        let g='',res=[];
        [100,200,300].forEach((v,i)=>{
          const y=24+48*i;
          let p=200;
          g+=label(16,y+4,'ABC'[i])+line(51,y,273,y,grid,2);
          for(let j=0;j<n;j++){
            g+=dot(X(p),y,gray,2);
            p+=rate*(v-p);
          }
          res.push(v-p);
          g+=line(X(p),y,X(v),y,orange,3)+dot(X(v),y,green,7,'none')+dot(X(p),y);
          g+=label(X(v),153,v);
        });
        return [g,`预测 ${res.map((r,i)=>fmt(100*(i+1)-r,4)).join('、')}。剩余残差 ${res.map(r=>fmt(r,4)).join('、')}。每轮残差乘以 ${fmt(1-rate)}。`,161];
      });
  });
})();
