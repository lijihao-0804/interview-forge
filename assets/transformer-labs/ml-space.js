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
  const dot = (x,y,c=blue,r=4,fill=c) =>
    `<circle cx="${x}" cy="${y}" r="${r}" stroke="${c}" stroke-width="1.6" fill="${fill}"/>`;
  const label = (x,y,s,c=ink,align='middle') =>
    `<text x="${x}" y="${y}" fill="${c}" text-anchor="${align}">${s}</text>`;
  const curve = (points,c=blue,w=2) =>
    `<polyline fill="none" stroke="${c}" stroke-width="${w}" stroke-linejoin="round" points="${points.join(' ')}"/>`;

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-space');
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

  window.TransformerLabs.register('ml-means', root => {
    lab(root,[['初始中心',0,['2 和 8','1 和 2','8 和 10']],['步骤',1,0,5]],
      '菱形表示中心。奇数步就近分配（等距归左），偶数步按簇均值更新，虚线显示下一次分配的分界。',(seed,n)=>{
        const xs=[1,2,3,8,9,10],X=x=>24+28*(x-1);
        let c=[[2,8],[1,2],[8,10]][seed],ids=[],old=c;
        const assign=()=>xs.map(x=>Number(x>mean(c)));
        for(let i=1;i<=n;i++){
          old=c;
          if(i%2) ids=assign();
          else c=c.map((_,j)=>mean(xs.filter((x,k)=>ids[k]===j)));
        }
        const colors=[blue,orange],m=X(mean(c));
        let g=line(15,89,285,89)+line(m,9,m,105,gray,1,'4 3');
        xs.forEach((x,i)=>{
          const j=ids[i];
          if(n) g+=line(X(c[j]),34,X(x),89,colors[j]);
          g+=dot(X(x),89,colors[j]||gray,5)+label(X(x),114,x);
        });
        c.forEach((v,i)=>{
          const x=X(v);
          g+=line(X(old[i]),27,x,27,colors[i],3)+curve([[x-7,27],[x,20],[x+7,27],[x,34],[x-7,27]],colors[i],3);
        });
        const cost=sum(ids.map((j,i)=>(xs[i]-c[j])**2));
        const stable=n&&assign().every((j,i)=>ids[i]===j)&&c.every((v,j)=>v===mean(xs.filter((x,i)=>ids[i]===j)));
        return [g,`${!n?'初始化':n%2?'分配后':'更新后'}，中心为 ${c.map(v=>fmt(v)).join('、')}。${n?'簇内平方和 '+fmt(cost)+'。':''}${stable?'分配和中心均已稳定。':''}`,126];
      });
  });

  window.TransformerLabs.register('ml-density', root => {
    lab(root,[['半径 eps',1,0.4,1.5,0.1],['最少样本数',4,2,6],['观察点编号',4,1,11]],
      '圈内计数含自身。实心为核心点，空心为边界点，叉为噪声。大圈只显示所选点的邻域。',(eps,min,k)=>{
        const pts=[[52,69],[70,51],[72,86],[83,68],[111,71],[179,107],[212,99],[234,122],[250,89],[217,71],[149,142]];
        const [x,y]=pts[k-1],r=eps*32;
        const near=pts.map(([a,b])=>pts.map(([u,v])=>Math.hypot(a-u,b-v)<=r+1e-8));
        const core=near.map(row=>row.filter(Boolean).length>=min);
        const types=near.map((row,i)=>core[i]?0:row.some((b,j)=>b&&core[j])?1:2);
        let g=dot(x,y,gray,r,'var(--brand-soft)')+dot(x,y,ink,8,'none');
        pts.forEach(([u,v],i)=>{
          g+=types[i]===2?line(u-5,v-5,u+5,v+5,orange,2)+line(u-5,v+5,u+5,v-5,orange,2):
            dot(u,v,blue,5,types[i]?'var(--panel)':blue);
          g+=label(u,v-9,i+1);
        });
        return [g,`${k} 号邻域有 ${near[k-1].filter(Boolean).length} 个点，是${['核心点','边界点','噪声'][types[k-1]]}。全图共 ${core.filter(Boolean).length} 个核心点。`,194];
      });
  });

  window.TransformerLabs.register('ml-project', root => {
    lab(root,[['投影角 °',0,0,180]],
      '中心化二维数据，横纵同尺度。实心点沿垂线落到轴上，空心点为一维坐标重建的位置。',a=>{
        const pts=[[74,38],[55,49],[30,5],[8,21]].flatMap(([x,y])=>[[x,y],[-x,-y]]);
        const t=a*Math.PI/180,c=Math.cos(t),s=Math.sin(t);
        const total=sum(pts.map(([x,y])=>x*x+y*y));
        const best=Math.atan2(sum(pts.map(([x,y])=>2*x*y)),sum(pts.map(([x,y])=>x*x-y*y)))*90/Math.PI;
        let g=line(40,100,260,100)+line(150,5,150,195)+line(150-94*c,100+94*s,150+94*c,100-94*s,blue,2);
        const kept=sum(pts.map(([x,y])=>{
          const z=c*x+s*y,u=150+z*c,v=100-z*s;
          g+=line(150+x,100-y,u,v,orange,1.5)+dot(150+x,100-y,ink,3)+dot(u,v,blue,4,'var(--panel)');
          return z*z;
        }));
        return [g,`保留方差 ${pct(kept/total)}，相对重建平方误差 ${pct(1-kept/total)}。第一主成分方向约 ${fmt(best,1)}°。`,200];
      });
  });
})();
