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

  // Each bundle is loaded independently. Keep controls mounted during redraws.
  function lab(root, fields, note, draw) {
    root.classList.add('ml-audit');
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

  window.TransformerLabs.register('ml-threshold', root => {
    lab(root,[['报警阈值',0.5,0,1,0.05]],
      '构造与正文一致的 1000 次检测。分数 ≥ 阈值就报警。上方两行分别对应真实故障、正常，橙点为当前决策。',t=>{
        // Score in hundredths, actual positives, actual negatives.
        const bins=[[90,35,2],[70,25,8],[50,20,30],[30,15,160],[10,5,700]];
        function stats(q){
          const alarm=bins.filter(([s])=>s>=q);
          const tp=sum(alarm.map(b=>b[1])),fp=sum(alarm.map(b=>b[2]));
          return {tp,fp,r:tp/100,f:fp/900,p:tp+fp?tp/(tp+fp):null};
        }
        const now=stats(Math.round(100*t)),{tp,fp,r,f,p}=now;
        const path=[stats(101),...bins.map(b=>stats(b[0]))];
        let g='';
        [tp,100-tp,fp,900-fp].forEach((v,i)=>{
          const x=4+i%2*149,y=4+Math.floor(i/2)*31;
          g+=rect(x,y,143,28,i===1||i===2?orange:green,0.15+0.32*v/(i<2?100:900))+
            label(x+71,y+19,['检出 TP','漏报 FN','误报 FP','排除 TN'][i]+' '+v);
        });
        [0,1].forEach(i=>{
          const x=18+149*i;
          const xy=s=>[x+110*(i?s.r:s.f),185-90*(i?s.p:s.r)];
          g+=line(x,95,x,185,gray)+line(x,185,x+110,185,gray)+label(x+55,85,i?'PR · 精确率':'ROC · 召回率');
          g+=label(x+55,203,i?'召回率':'误报率')+label(x-8,99,1)+label(x-8,190,0)+label(x+117,190,1);
          g+=curve(path.slice(i).map(xy));
          if(!i||p!==null) g+=dot(...xy(now),orange,5);
        });
        return [g,`TP ${tp}，FN ${100-tp}，FP ${fp}，TN ${900-fp}。Precision ${p===null?'未定义（无报警）':pct(p)}，Recall ${pct(r)}，F1 ${pct(2*tp/(100+tp+fp))}，FPR ${pct(f)}。得分只有 0.1、0.3、0.5、0.7、0.9 五档。`,212];
      });
  });

  window.TransformerLabs.register('ml-folds', root => {
    lab(root,[['划分方式',0,['普通五折','时间递增']],['第几轮',1,1,5]],
      '开发集按时间排成十段，每行一轮。蓝色训练，橙色验证，灰色暂不用。最终测试集始终独立。',(mode,n)=>{
        let g='',train=[],valid=[];
        for(let i=1;i<=5;i++){
          const y=5+29*i;
          g+=label(12,y+14,i)+ (i===n?rect(0,y-3,298,26,blue,0.12):'');
          for(let j=1;j<=10;j++){
            const v=mode?j===5+i:Math.ceil(j/2)===i;
            const tr=mode?j<5+i:!v;
            if(i===n&&v) valid.push(j);
            if(i===n&&tr) train.push(j);
            if(i===1) g+=label(39+(j-1)*27,19,j);
            g+=rect(28+(j-1)*27,y,22,19,v?orange:tr?blue:grid,i===n?1:0.52);
          }
        }
        return [g,`第 ${n} 轮训练 ${train.length} 段，验证第 ${valid.join('、')} 段。${train.some(j=>j>valid[0])?'训练集包含验证期之后的观测，不适合预测未来。':'本轮训练数据均早于验证期。'}`,181];
      });
  });

  window.TransformerLabs.register('ml-leak', root => {
    lab(root,[['测试 RTT (ms)',300,120,1000,10]],
      '训练 RTT 为 80、100、120 ms。每组从上到下是三个训练点的标准分数。橙色方案让测试值参与 fit。',v=>{
        const train=[80,100,120],X=z=>150+69*z;
        let g='';
        const scores=[train,[...train,v]].map((data,i)=>{
          const m=mean(data),s=Math.sqrt(mean(data.map(x=>(x-m)**2))),y=47+69*i;
          const z=train.map(x=>(x-m)/s);
          g+=label(5,y-24,i?'全量拟合':'仅训练集',ink,'start')+label(295,y-24,`μ ${fmt(m)}   σ ${fmt(s)}`,ink,'end')+
            line(12,y,288,y)+line(150,y-13,150,y+13,gray);
          z.forEach((q,j)=>g+=line(X(q),y,X(q),y+(j-1)*10,gray)+dot(X(q),y+(j-1)*10,i?orange:blue,3.5,j===1?undefined:'none'));
          return z[1];
        });
        for(let j=-2;j<=2;j++) g+=label(X(j),149,j);
        return [g,`100 ms（实心点）的标准分数从 ${scores[0]} 变成 ${fmt(scores[1],3)}。测试值改变了训练表示，即使没有使用测试标签也会泄漏。`,160];
      });
  });
})();
