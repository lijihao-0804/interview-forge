(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((x,y) => x+y,0);
  const fmt = x => +x.toFixed(2);
  const pct = x => fmt(100*x)+'%';
  const note = s => '<div class="tl-note">'+s+'</div>';
  const cell = (s,k=0) => `<span class="infra-c${k}">${s}</span>`;
  const grid = (n,a) => `<div class="infra-grid" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${a.join('')}</div>`;
  const track = (label,parts,max) => `<div>${label}<div class="infra-track">${parts.map((x,i)=>`<i class="infra-c${i%3+1}" style="width:${100*x/max}%"></i>`).join('')}</div></div>`;
  const plot = (a,max) => `<div class="infra-plot">${a.map(x=>`<i title="${fmt(x)}" style="height:${100*x/max}%"></i>`).join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-service">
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

  window.TransformerLabs.register('infra-queue', root => {
    mount(root, [["并发槽位",1,5,2],["等待位",0,12,4],["到达间隔毫秒",1,6,2]], (c,q,d)=>{
      const end=seq(c,()=>0),lat=[],finish=[]
      const cells=seq(16,i=>{
        const t=d*i
        if(finish.filter(x=>x>t).length>=c+q) return cell('拒',3)
        const j=end.indexOf(Math.min(...end)),w=Math.max(0,end[j]-t)
        end[j]=t+w+10
        finish.push(end[j])
        lat.push(w+10)
        return cell(w,w?1:2)
      })
      return [note('16 个请求先到先服务，每个占一槽 10 毫秒，同刻先释放。按到达顺序标等待毫秒，拒绝不计入响应。')+grid(4,cells),
        `接纳 ${lat.length}/16，平均响应 ${fmt(sum(lat)/lat.length)} 毫秒，最大等待 ${Math.max(...lat)-10} 毫秒。拒绝率 ${pct(1-lat.length/16)}。`]
    });
  });

  window.TransformerLabs.register('infra-autoscale', root => {
    mount(root, [["常驻副本",1,3,1],["启动秒数",0,6,3],["缩容等待秒数",0,5,2]], (base,lag,hold)=>{
      let q=0
      const traffic=seq(16,i=>i>=2&&i<9?35:8)
      const count=traffic.map((_,i)=>i>=2+lag&&i<9+hold?4:base)
      const backlog=traffic.map((x,i)=>q=Math.max(0,q+x-count[i]*10))
      return [note('每秒先到达再处理，单副本每秒 10 个。第 3–9 秒流量从 8 升至 35，突增时申请扩到 4，回落并等待后缩回。')+note('逐秒就绪副本数')+grid(8,count.map(x=>cell(x,x===4?2:1)))+note('同一顺序的秒末积压，纵轴 0–150 个')+plot(backlog,150),
        `峰值积压 ${Math.max(...backlog)} 个，末尾剩余 ${q} 个，共 ${sum(count)} 个就绪副本秒。缩容仅看流量，可能拖慢清积压。`]
    });
  });

  window.TransformerLabs.register('infra-gang', root => {
    mount(root, [["甲机占用卡数",0,4,2],["每进程需卡",1,4,2]], (a,n)=>{
      const left=[4-a,a],slots=sum(left.map(x=>Math.floor(x/n))),ok=slots>=2
      let next=0
      return [note('两台四卡机共占四卡。每进程不能跨机，两个进程必须同时启动。先填甲机，失败则全部保留。')+grid(4,left.flatMap(x=>seq(4,i=>{
        if(i>=x) return cell('占',3)
        if(ok&&i<n*Math.floor(x/n)&&next<2*n) return cell(1+Math.floor(next++/n),2)
        return cell('空')
      }))),
        `空卡分布 ${left.join(' + ')}，可容纳 ${slots} 个完整进程。${ok?'整组启动。':2*n>4?'总量不足，迁移无效。':'总量足够，需整理碎片。'}`]
    });
  });

  window.TransformerLabs.register('infra-series', root => {
    mount(root, [["副本数",1,20,5],["用户标签",["无","千名用户","十万名用户"]],["指标",["计数器","经典直方图"]]], (r,u,h)=>{
      const a=[r,r*4,r*4*3,r*12*[1,1000,100000][u],r*12*[1,1000,100000][u]*(h?13:1)]
      return [note('假设所有组合出现。4 路由、3 状态，直方图含 10 个有限桶、无穷桶、总和与计数。条长按十进对数显示。')+a.map((x,i)=>track(['副本','× 路由','× 状态','× 用户','× 指标分量'][i]+` · ${x}`,[Math.log10(x)],9)).join(''),
        `共 ${a[4]} 条序列，每 15 秒采一次，每分钟 ${4*a[4]} 个样本。高基数用户标识可移入日志。`]
    });
  });

  window.TransformerLabs.register('infra-budget', root => {
    mount(root, [["故障分钟",1,120,30],["期间失败率（%）",1,100,80]], (m,p)=>{
      const allowed=43200,fail=m*1000*p/100
      return [note('30 天每分钟 1000 次请求，其他时间全部成功。目标成功率 99.9%，月预算 43200 次。每格代表预算的 1%，末格向上取整。')+grid(10,seq(100,i=>cell(i*432<fail?'×':'·',i*432<fail?3:0))),
        `失败 ${fail} 次，消耗 ${pct(fail/allowed)}，${fail>allowed?'超出':'剩余'} ${Math.abs(allowed-fail)} 次。故障期消耗速度为均匀预算的 ${p*10} 倍。`]
    });
  });
})();
