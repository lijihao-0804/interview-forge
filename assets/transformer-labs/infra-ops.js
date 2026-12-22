(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const fmt = x => +x.toFixed(2);
  const pct = x => fmt(100*x)+'%';
  const note = s => '<div class="tl-note">'+s+'</div>';
  const cell = (s,k=0) => `<span class="infra-c${k}">${s}</span>`;
  const grid = (n,a) => `<div class="infra-grid" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${a.join('')}</div>`;
  const track = (label,parts,max) => `<div>${label}<div class="infra-track">${parts.map((x,i)=>`<i class="infra-c${i%3+1}" style="width:${100*x/max}%"></i>`).join('')}</div></div>`;
  const bars = (names,a,unit,max=Math.max(...a)) => a.map((x,i)=>track(names[i]+' · '+fmt(x)+' '+unit,[x],max||1)).join('');

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-ops">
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

  window.TransformerLabs.register('infra-restore', root => {
    mount(root, [["保存间隔（步）",2,20,8],["故障步",1,39,23]], (k,f)=>{
      const saved=Math.floor(f/k)*k,writes=Math.floor(39/k),extra=f-saved
      return [note('共 40 步，每步 1 秒。整倍数步结束后同步写 2 秒，末步免写。仅故障一次，发生在该步可能的保存之后，恢复固定 3 秒。')+grid(8,seq(40,i=>{
        const t=i+1
        return t<=f&&t>saved?cell('重',3):t%k===0&&t<40?cell('存',2):cell(t,t<=saved?1:0)
      })),
        `从第 ${saved} 步的状态恢复，重算 ${extra} 步。写盘 ${writes*2} 秒，总耗时 ${43+extra+writes*2} 秒。第 0 步为初始状态。`]
    });
  });

  window.TransformerLabs.register('infra-canary', root => {
    mount(root, [["灰度占比（%）",1,50,5],["新版错误率（%）",0,10,4]], (p,e)=>{
      const n=100*p,bad=p*e,old=100-p,all=(old+bad)/100
      return [note('窗口内一万次请求，旧版错误率 1%。新版超过 2% 即回滚，否则至少观察 500 次再放量。示例规则不做显著性推断。')+track(`新版 ${n} 次，旧版 ${10000-n} 次`,[n,10000-n],10000)+bars(['旧版','新版','全站'],[1,e,all],'%',10),
        `新版失败 ${bad} 次，全站失败 ${old+bad} 次。${e>2?'回滚':n<500?'继续观察':'允许下一档灰度'}。${all<=2&&e>2?'只看全站将漏报。':'按版本分别计算分母。'}`]
    });
  });

  window.TransformerLabs.register('infra-cost', root => {
    mount(root, [["峰值请求/秒",20,200,100],["目标负载（%）",40,100,80],["备用副本",0,2,1]], (q,u,r)=>{
      const n=Math.ceil(100*q/(25*u)),total=n+r
      return [note('同一请求分布下单副本压测达标上限 25 次/秒。全时在线，每副本每小时 12 元，平均流量为峰值一半，假设全部成功。')+grid(5,seq(total,i=>i<n?cell('主',1):cell('备',2)))+track('失去一台后的目标容量覆盖率（满格截断）',[Math.min(q,(total-1)*25*u/100)],q),
        `需 ${total} 台，时费 ${total*12} 元，每万次 ${fmt(total*12*10000/(q*1800))} 元。失去一台后按目标负载每秒可接 ${fmt((total-1)*25*u/100)} 次。`]
    });
  });

  window.TransformerLabs.register('infra-choose', root => {
    mount(root, [["最低请求/秒",10,100,45],["最高九五分位毫秒",20,120,80],["显存 GB",8,32,24]], (q,t,m)=>{
      const rows=[[20,35,12],[65,95,18],[80,60,24],[95,75,16]]
      let chosen=''
      const view=rows.map((a,i)=>{
        const ok=[a[0]>=q,a[1]<=t,a[2]<=m],name=['直接','合批','编译','量化'][i]
        if(!chosen&&ok.every(Boolean)) chosen=name
        return grid(4,[cell(name),...a.map((x,j)=>cell(x+(ok[j]?'✓':'×'),ok[j]?2:3))])
      })
      return [note('示例压测，质量都达标。按本团队维护难度由低到高排列，选第一条全部通过的方案。')+grid(4,['方案','吞吐','延迟','显存'].map(x=>cell(x)))+view.join(''),
        `可行 ${rows.filter(([a,b,c])=>a>=q&&b<=t&&c<=m).length} 项。${chosen?'优先验证「'+chosen+'」方案。':'没有合格项，需调整资源或重新设计。'}`]
    });
  });

  window.TransformerLabs.register('infra-release', root => {
    mount(root, [["阳性阈值（%）",10,95,60],["回滚演练",["成功","失败"]],["血缘",["齐全","缺数据版本"]]], (t,r,l)=>{
      const scores=[98,90,85,77,71,68,53,35,82,64,50,46,30,21,14,8]
      const tp=scores.slice(0,8).filter(x=>x>=t).length,fp=scores.slice(8).filter(x=>x>=t).length
      const gates=[tp>=6,fp<=1,!r,!l]
      return [note('前两行实际为阳性，后两行实际为阴性。分数达到阈值判阳，× 为误判。验收要求至少检出 6 张、误报至多 1 张，并通过两项运维检查。')+grid(4,scores.map((x,i)=>(x>=t)===(i<8)?cell(x+'✓',2):cell(x+'×',3)))+grid(4,gates.map((v,i)=>cell(['召回','误报','回滚','血缘'][i]+(v?'✓':'×'),v?2:3))),
        `召回率 ${pct(tp/8)}，误报 ${fp} 张。${gates.every(Boolean)?'允许小流量试发':'阻止发布'}。小样本仅演示门禁逻辑，假定其余验收项通过。`]
    });
  });

  window.TransformerLabs.register('infra-quant', root => {
    mount(root, [["批量",1,64,16],["解包微秒",0,8000,1500]], (b,u)=>{
      const compute=b*0.14,base=Math.max(14,compute),packed=Math.max(3.5,compute)+u/1000
      return [note('70 亿参数每批读一次，带宽 1 TB/s，算力 100 TFLOP/s，每参数每样本 2 次浮点操作。搬运与计算完全重叠，解包串行，忽略量化元数据。')+bars(['半精度读权重','四位读权重','共同计算'],[14,3.5,compute],'毫秒',14)+track('四位关键路径 ＋ 解包',[Math.max(3.5,compute),u/1000],17),
        `半精度 ${fmt(base)} 毫秒，四位 ${fmt(packed)} 毫秒，速度比 ${fmt(base/packed)}。解包需低于 ${Math.round(1000*(base-Math.max(3.5,compute)))} 微秒才有收益。`]
    });
  });
})();
