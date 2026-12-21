(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-observe-cell${on?' os-observe-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-observe-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-observe-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-observe"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-observe-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-observe-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-threads', root => {
    lab(root,[['采样秒数',1,5,2],['线程甲每秒时钟滴答',0,100,90],['逻辑核数',2,8,4]],'模拟同一进程两个线程的用户态与内核态累计时间，每秒 100 滴答。甲恒速，乙只在首秒用 80 滴答。忽略舍入。',(t,r,c)=>{
      const a=t*r,b=80,pct=(a+b)/t;
      return [line('线程号','起点','终点','增量')+line(301,120,120+a,a)+line(302,900,900+b,b)+
        bar('甲占一核（%）',r,100)+bar('乙占一核（%）',80/t,100),
        `${a===b?'两者持平':a>b?'热点为 301':'热点为 302'}。进程占单核 ${pct.toFixed(1)}%，占整机 ${(pct/c).toFixed(1)}%。累计值大未必本轮最忙。`];
    });
  });

  window.TransformerLabs.register('os-pss', root => {
    lab(root,[['进程数',2,6,2],['每进程私有页',0,100,30]],'每进程驻留 100 页，每页 4 KiB。其余页由全部进程各映射一次，无其他映射。每行表示一个进程的分摊。',(n,p)=>{
      const shared=100-p,pss=p+shared/n;
      return [seq(n,i=>row(cell('进程 '+(i+1)),cell('私有 '+p,true),cell('分摊 '+(shared/n).toFixed(1)))+
        `<div class="os-observe-time"><b style="width:${p}%"></b><em style="width:${shared/n}%"></em></div>`).join('')+
        '每行满格是 100 页。实色为私有页，斜线为共享页中计入该进程的份额。'+
        bar('驻留集 RSS 之和（页）',n*100,n*100)+bar('分摊量 PSS 之和（页）',n*p+shared,n*100),
        `每进程 PSS 为 ${(pss*4).toFixed(2)} KiB。实际共 ${4*(n*p+shared)} KiB，直接相加多算 ${4*(n-1)*shared} KiB。`];
    });
  });

  window.TransformerLabs.register('os-quota', root => {
    lab(root,[['后台线程',1,6,4],['预算（核毫秒）',50,200,100],['请求唤醒毫秒',25,90,40]],'周期 100 毫秒，核数充足。每条后台线程从零时刻最多跑 25 毫秒，预算不足就停止且不补做。前台唤醒后需 4 毫秒，下周期独享预算。',(n,b,t)=>{
      const used=Math.min(25*n,b),first=Math.min(b-used,4),wait=first===4?0:100-t-first;
      const finish=t+4+wait;
      return [bar('后台完成量（核毫秒）',used,200)+bar('剩余预算（核毫秒）',b-used,200)+
        '前台时间轴（毫秒）'+
        `<div class="os-observe-time"><i style="width:${t}%"></i><b style="width:${first}%"></b><em style="width:${wait}%"></em><b style="width:${4-first}%"></b></div>`+
        line('唤醒 '+t,'首段计算 '+first,'节流 '+wait,'补算 '+(4-first))+'实色为运行，斜线为节流。',
        `前台等 ${wait} 毫秒，在 ${finish} 毫秒完成。后台少做 ${25*n-used} 核毫秒，比较延迟时也要核对完成量。`];
    });
  });

  window.TransformerLabs.register('os-space', root => {
    lab(root,[['新文件个数',1,32,18],['每个字节数',0,12288,1]],'初有 24 个空闲数据块、16 个空闲索引节点。块长 4096 字节，空文件无数据块。按整个文件预留，忽略目录增长与额外元数据。',(n,s)=>{
      const k=Math.ceil(s/4096),ok=Math.min(n,16,k?Math.floor(24/k):n);
      const grid=(count,used)=>seq(count/8,r=>row(...seq(8,j=>cell(r*8+j<used?'占':'空',r*8+j<used)))).join('');
      const causes=[ok===16?'节点耗尽':'',24-ok*k<k?'块不足':''].filter(Boolean);
      return ['索引节点'+grid(16,ok)+'数据块'+grid(24,k*ok),
        `成功 ${ok}/${n}，剩 ${24-ok*k} 块、${16-ok} 个节点。${ok<n?causes.join('且'):'全部可放下'}。尾块浪费共 ${ok*(k*4096-s)} 字节。`];
    });
  });

  window.TransformerLabs.register('os-recovery', root => {
    lab(root,[['完成步骤',0,5,3],['文件同步',['执行','跳过']],['目录同步',['执行','跳过']]],'同目录原子替换，旧版已持久。假设本地文件系统支持文件和目录同步且设备守约。只判新版保证，未同步可能提前落盘。',(step,file,dir)=>{
      const data=step>=2&&!file,name=step>=4&&!dir,safe=data&&name,ack=step>=5;
      const stages=['写临时文件','同步文件','原子改名','同步目录','回复成功'];
      return [stages.map((x,i)=>{
        const skip=i===1&&file||i===3&&dir;
        return row(cell(i+1),cell(x,false,3),cell(skip?'跳过':step>i?'完成':'待做',step>i&&!skip,2));
      }).join('')+line('当前可见 '+(step>=3?'新版':'旧版'),'新版保证 '+(+data + +name)+'/2'),
        safe?'断电后新版内容和名称均有保证。'+(ack?'已回复。':'可以回复。'):
          (ack?'过早回复。':'尚不能确认新版。')+(data?'':'缺文件内容保证。')+(name?'':'缺目录项保证。')];
    });
  });
})();
