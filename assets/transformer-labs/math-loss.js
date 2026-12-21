(() => {
  'use strict';

  const ink = 'currentColor', blue = 'var(--brand)', red = 'var(--math-alt)';
  const list = (n, fn) => Array.from({length:n}, (_, i) => fn(i));
  const join = (n, fn) => list(n, fn).join('');
  const sum = a => a.reduce((s, x) => s + x, 0);
  const f = (x, n = 4) => String(+x.toFixed(n));
  const X = [[0,1],[1,0],[3,4],[4,3]];
  const names = 'ABCD';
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
    root.innerHTML = `<div class="math-loss">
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

  window.TransformerLabs.register('math-entropy', root => {
    mount(root, [["真实点击份数（共 6）",1,5,4],["模型点击份数（共 60）",1,59,30]],
      '横轴为模型概率，曲线显示 1/60 到 59/60。虚线为真实熵，橙段是额外代价。单位为纳特。', (i,j)=>{
       const p=i/6,q=j/60,H=x=>-p*Math.log(x)-(1-p)*Math.log1p(-x),y=x=>154-39*H(x),x=24+252*q;
       return [axis(0,1)+curve(t=>[24+252*(1+58*t)/60,y((1+58*t)/60)])+line(24,y(p),276,y(p),ink,1,'4 3')+line(x,y(p),x,y(q),red,4)+dot(x,y(q),red),
       `p=${f(p)}，q=${f(q)}。交叉熵 ${f(H(q))} = 熵 ${f(H(p))} + 相对熵 ${f(H(q)-H(p))}。`];
      });
  });

  window.TransformerLabs.register('math-softmax', root => {
    mount(root, [["分数差（ln 3 的倍数）",-4,4,1],["共同平移",-1000,1000,0,100],["标签",["点击","未点"]]],
      '上排为未点，下排为点击。横条表示概率，右侧为分数梯度，按单行交叉熵计算。', (d,b,k)=>{
       const z=[b,b+d*Math.log(3)],e=z.map(x=>Math.exp(x-Math.max(...z))),p=e.map(x=>x/sum(e));
       return [txt(47,22,'分数')+txt(154,22,'概率')+txt(260,22,'梯度')+join(2,i=>{
         const y=58+70*i;
         return txt(47,y,f(z[i],2))+rect(96,y-16,112*p[i],21,i===1-k?blue:red)+txt(152,y+24,f(p[i]))+txt(260,y,f(p[i]-(i===1-k?1:0)));
       }),`先减去最大分数 ${f(Math.max(...z))}。损失 ${f(-Math.log(p[1-k]))}，两项梯度之和为 0，共同平移不改变概率。`];
      });
  });

  window.TransformerLabs.register('math-penalty', root => {
    mount(root, [["系数 c（ln 3 的倍数）",0,3,1,0.1],["惩罚",["无","λ=1/(8 ln 3)"]]],
      '四行可分，h=(c,−c)。横轴为 c，实线为平均交叉熵，橙线额外计入 λc²。', (a,k)=>{
       const l=k/(8*Math.log(3)),c=a*Math.log(3),L=x=>Math.log1p(Math.exp(-x)),R=x=>L(x)+l*x*x;
       const point=t=>[24+252*t,156-100*R(3*Math.log(3)*t)];
       const d=2*l*c-1/(1+Math.exp(c));
       return [axis(0,'3ln3')+curve(t=>[24+252*t,156-100*L(3*Math.log(3)*t)])+(k?curve(point,red):'')+dot(...point(a/3),ink,5),
       `交叉熵 ${f(L(c))}，总损失 ${f(R(c))}，导数 ${f(d)}。${Math.abs(d)<1e-8?'两股作用平衡。':d<0?'局部增大 c 会下降。':'局部减小 c 会下降。'}`];
      });
  });

  window.TransformerLabs.register('math-information', root => {
    mount(root, [["划分",["总分高低","词面至少 1","差值正负","行号"]]],
      '每组宽度代表组概率，橙色高度是组内点击率。四行等权，使用自然对数。', k=>{
       const g=['0011','0111','0101','0123'][k];
       let h=0,x=20;
       const fig=[...new Set(g)].map(v=>{
         const rows=list(4,i=>i).filter(i=>g[i]===v),p=sum(rows.map(i=>i%2))/rows.length,w=65*rows.length;
         if(p>0&&p<1)h-=w/260*(p*Math.log(p)+(1-p)*Math.log(1-p));
         const bar=rect(x,38,w-2,108,blue)+rect(x,146-108*p,w-2,108*p,red)+txt(x+w/2,25,rows.map(i=>names[i]).join(''))+txt(x+w/2,169,f(p,2));
         x+=w;return bar;
       }).join('');
       return [fig,`点击熵 ${f(Math.LN2)}，条件熵 ${f(h)}，互信息 ${f(Math.LN2-h)} 纳特。${k===3?'编号记住了训练标签，不能据此判断新行。':''}`];
      });
  });

  window.TransformerLabs.register('math-leakage', root => {
    mount(root, [["拟合数据",["全表","仅训练"]],["留出词面增量",0,4,0]],
      '横轴为中心化主成分坐标，按行错开。A、B 训练，橙点 C、D 留出。轴朝第一坐标为正。', (k,d)=>{
       const m=X.map(([x,y],i)=>[x+(i>=2?d:0),y]),n=k?2:4;
       const avg=j=>sum(m.slice(0,n).map(row=>row[j]))/n;
       const z=m.map(([x,y])=>[x-avg(0),y-avg(1)]);
       const g=(a,b)=>sum(z.slice(0,n).map(r=>r[a]*r[b]));
       const t=.5*Math.atan2(2*g(0,1),g(0,0)-g(1,1)),u=Math.cos(t),v=Math.sin(t),p=z.map(([x,y])=>x*u+y*v);
       return [line(150,6,150,176,ink,1,'3 3')+join(4,i=>{
         const y=24+i*44;
         return txt(13,y+5,names[i])+line(32,y,268,y,'var(--line)')+dot(150+27*p[i],y,i<2?blue:red,6);
       }),`第一轴 (${f(u)}, ${f(v)})。四行坐标 ${p.map(x=>f(x,3)).join('、')}。${k?'训练轴固定，留出坐标仍可能漂移。':'测试特征参与了预处理，不能视为独立评估。'}`];
      });
  });

  window.TransformerLabs.register('math-fit', root => {
    mount(root, [["已更新步数",0,80,1],["惩罚",["按书稿设置","关闭"]]],
      '训练与留出输入均为 −1、1，标签依次为 0、1。学习率为 1，对称性使截距恒为零。两条线是留出点击概率。', (n,k)=>{
       const l=k?0:1/(4*Math.log(3)),q=[.5];
       let c=0;
       const weights=[c];
       for(let i=0;i<80;i++){
         c+=1-q[i]-l*c;
         weights.push(c);
         q.push(1/(1+Math.exp(-c)));
       }
       const p=q[n],x=24+252*n/80;
       return [axis(0,80)+line(24,86,276,86,ink,1,'4 3')+line(x,16,x,156,ink)
       +join(2,j=>{
         const y=i=>156-140*(j?q[i]:1-q[i]),color=j?red:blue;
         return path(list(81,i=>[24+252*i/80,y(i)]),color)+dot(x,y(n),color,5)+txt(287,y(80)+5,j?'D':'C');
       }),`第 ${n} 步 c=${f(weights[n],5)}。留出概率 (${f(1-p)}, ${f(p)})，平均交叉熵 ${f(-Math.log(p),5)}，准确率 ${n?100:50}%。`];
      });
  });

  window.TransformerLabs.register('math-stress', root => {
    mount(root, [["系数（ln 3 的倍数）",1,10,1],["留出标签",["原标签","D 改为未点"]]],
      'C、D 分数为 −c、c，阈值 0.5。橙柱是 D 的单行损失，虚线标出平均值，纵轴固定 0 至 11。', (a,k)=>{
       const c=a*Math.log(3),l=Math.log1p(Math.exp(-c)),m=l+k*c/2;
       return [join(2,i=>{
         const v=l+i*k*c;
         return rect(56+130*i,149-12*v,58,12*v,i?red:blue)+txt(85+130*i,174,i?'D':'C');
       })+line(20,149-12*m,280,149-12*m,ink,1,'4 3'),
       `单行损失 ${f(l)}、${f(l+k*c)}。准确率 ${k?50:100}%，平均交叉熵 ${f(m,6)}。${k?'两条标签都为零，无法计算 ROC 曲线下面积。':'两行都正确，继续增大分数绝对值仍能降低损失。'}`];
      });
  });

  window.TransformerLabs.register('math-condition', root => {
    mount(root, [["已知条件",["词面至少 1","已点击"]],["C 的总份数",1,5,1]],
      '所有副本等可能，宽度代表份数。灰底排除，橙底为两事件交集，括线圈出保留质量。', (k,n)=>{
       const w=264/(3+n);
       let x=18;
       const fig=join(4,i=>{
         const a=w*(i===2?n:1),ok=k?i%2:i;
         const bar=rect(x,44,a-2,68,i%2?red:ok?blue:ink,ok?.48:.08)+txt(x+a/2,83,names[i])+(ok?path([[x,120],[x,131],[x+a-2,131],[x+a-2,120]],ink):'');
         x+=a;return bar;
       });
       const d=k?2:n+2;
       return [txt(150,25,`共 ${n+3} 份`)+fig+txt(150,163,`保留 ${d} 份`),`${k?'P(M | Y)':'P(Y | M)'} = 2/${d} = ${f(2/d)}。交集占总体 2/${n+3}，并集占 ${n+2}/${n+3}。`];
      });
  });
})();
