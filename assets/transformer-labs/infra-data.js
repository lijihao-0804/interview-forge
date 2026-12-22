(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((x,y) => x+y,0);
  const fmt = x => +x.toFixed(2);
  const note = s => '<div class="tl-note">'+s+'</div>';
  const cell = (s,k=0) => `<span class="infra-c${k}">${s}</span>`;
  const grid = (n,a) => `<div class="infra-grid" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${a.join('')}</div>`;
  const track = (label,parts,max) => `<div>${label}<div class="infra-track">${parts.map((x,i)=>`<i class="infra-c${i%3+1}" style="width:${100*x/max}%"></i>`).join('')}</div></div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-data">
      <div class="tl-controls">${fields.map(([title,a,b,v])=>`<label>${title} ${Array.isArray(a)
        ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
        : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}</div>
      <div class="infra-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...controls.map(el=>{
        if (el.type==='range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.infra-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el=>el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('infra-shards', root => {
    mount(root, [["每片样本",["1","4","16","32","64","128"]],["打开耗时毫秒",1,20,5]], (i,l)=>{
      const size=[1,4,16,32,64,128][i],n=128/size,times=seq(4,j=>Math.floor((n+3-j)/4)*(l+size)),t=times[0]
      return [note('128 个样本轮流分片派给四个进程，每片打开一次，每样本读取 1 毫秒，无共享带宽争用。')+times.map((x,j)=>track(`进程 ${j} · ${x/(size+l)} 片，${x} 毫秒`,[x*l/(size+l),x*size/(size+l)],t)).join('')+note('条带依次累计打开和读取时间。'),
        `总计打开 ${n} 次，最慢进程用时 ${t} 毫秒。有效吞吐 ${fmt(128000/t)} 样本/秒，${times.filter(x=>!x).length} 个进程空闲。`]
    });
  });

  window.TransformerLabs.register('infra-shuffle', root => {
    mount(root, [["缓冲大小",1,24,4],["随机种子",1,50,7]], (n,seed)=>{
      const source=seq(24,i=>Math.floor(i/8)),pool=source.slice(0,n)
      const out=seq(24,i=>{
        seed=seed*16807%2147483647
        const j=Math.floor(seed/2147483647*pool.length),v=pool[j]
        if(i+n<24) pool[j]=source[i+n]
        else pool.splice(j,1)
        return v
      })
      const show=a=>grid(8,a.map(x=>cell('甲乙丙'[x],x+1)))
      return [note('输入按类排列。每次伪随机抽出一项，用下个输入补位，最后随机排空。')+show(source)+note('输出按行连续读取')+show(out),
        `相邻同类从 21 对变为 ${out.slice(1).filter((x,i)=>x===out[i]).length} 对，共 23 对。单次结果未必随缓冲增大而改善。`]
    });
  });

  window.TransformerLabs.register('infra-lineage', root => {
    mount(root, [["变化",["数据快照","训练镜像","验证集","发布阈值"]],["复用缓存",["开启","关闭"]]], (k,off)=>{
      const start=off?0:k,t=[8,60,6,1]
      return [note('假定确定性运行，按输入版本与上游产物精确匹配缓存。数据变化时全部失效。每个节点完成后才能进入下一步。')+t.map((x,i)=>grid(2,[cell(['预处理','训练','评估','门禁'][i],1),i<start?cell('复用'):cell(`重跑 ${x} 分`,3)])).join('<div>↓</div>'),
        `${off?"已禁用缓存":"已启用缓存"}，重跑 ${4-start} 步，需 ${sum(t.slice(start))} 分钟，节约 ${sum(t.slice(0,start))} 分钟。${k===2?'验证集只参与评估，假定训练不使用早停。':'门禁变化只影响发布判断，旧模型仍需保留版本记录。'}`]
    });
  });

  window.TransformerLabs.register('infra-batch', root => {
    mount(root, [["窗口毫秒",0,12,4],["批上限",1,6,4]], (w,b)=>{
      const arrivals=[0,1,3,7,8,14],rows=[],lat=[]
      let end=0,i=0
      while(i<arrivals.length){
        const start=Math.max(end,Math.min(arrivals[i]+w,arrivals[i+b-1]??Infinity))
        const batch=arrivals.slice(i,i+b).filter(x=>x<=start)
        end=start+3+batch.length
        rows.push(grid(3,[cell(batch.join('、')),cell(start,1),cell(end,2)]))
        lat.push(...batch.map(x=>end-x))
        i+=batch.length
      }
      return [note('单执行器，首请求到期或满批即就绪，忙时继续收集至上限。服务耗时为 3 毫秒加每请求 1 毫秒。')+grid(3,['到达时刻','开算','完成'].map(x=>cell(x)))+rows.join(''),
        `${rows.length} 批，${end} 毫秒清空。平均响应 ${fmt(sum(lat)/6)} 毫秒，最长 ${Math.max(...lat)} 毫秒。`]
    });
  });
})();
