(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-io-cell${on?' os-io-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-io-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-io-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-io"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-io-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-io-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-polling', root => {
    lab(root,[['到达毫秒',1,12,7],['轮询间隔',1,6,3],['读法',['非阻塞轮询','阻塞读','等待就绪再读']]],'从 0 开始，恰好同时则先到达。仅一个读者，忽略调度与调用开销，数据复制用 1 毫秒。',(t,d,m)=>{
      const empty=m?0:Math.ceil(t/d),read=m?t:empty*d;
      const track=seq(read+1,i=>cell(i+'<br>'+(i===read?'取':!m&&i%d===0?'空':i===t?'到':m?'眠':'·'),i===t));
      return ['高亮到达时刻，数字为毫秒'+row(...track.slice(0,9))+(track.length>9?row(...track.slice(9)):'')+
        bar('到达后延迟（含复制）',read+1-t,6),
        `空读 ${empty} 次，等待与读取共 ${empty+1+Number(m===2)} 次调用，${read+1} 毫秒完成。就绪后仍要读取。`];
    });
  });

  window.TransformerLabs.register('os-ready', root => {
    lab(root,[['监听数',10,100,60],['每十个活跃',1,10,1],['每批上限',1,20,4]],'活跃数向上取整。固定注册，每个就绪项只处理一次。比较用户态完整遍历 poll 数组与消费 epoll 返回项，不估算内核时间。',(n,r,b)=>{
      const k=Math.ceil(n*r/10);
      return ['监听表 · 实格就绪'+`<div class="os-io-grid">${seq(n,i=>cell(i<k?'●':'·',i<k)).join('')}</div>`+
        bar('遍历表项',n,n)+bar('消费返回项',k,n),
        `就绪 ${k} 项，少检查 ${n-k} 项。分批至少取 ${Math.ceil(k/b)} 次，未计注册、唤醒与系统调用成本。`];
    });
  });

  window.TransformerLabs.register('os-edge', root => {
    let bytes=6,pending=true,mode=0,events=0,msg='已到达一批数据。';
    function wait(){
      if(!pending){msg='本次无通知。';return;}
      events++;
      pending=!mode;
      msg='收到可读事件，尚未搬走数据。';
    }
    function read(all){
      const n=all?bytes:Math.min(2,bytes);
      bytes-=n;
      if(!bytes) pending=false;
      msg=`取走 ${n} 字节。`+(all||!n?'读到暂不可用（EAGAIN）。':'');
    }
    lab(root,[['触发方式',['水平 LT','边缘 ET']]],'切换模式从头开始。单读者、非阻塞、对端保持打开，仅一次到达。等待采用零超时，允许主动读。',m=>{
      if(m!==mode){bytes=6;pending=true;mode=m;events=0;msg='新一批到达。';}
      return [row(...seq(6,i=>cell(i<bytes?'存':'空',i<bytes)))+line('接收队列 '+bytes,pending?'→ 可通知':'无待领事件','已领 '+events),
        msg+(bytes&&!pending?' 队列还有数据，继续读到 EAGAIN，避免只等下一次边缘。':'')];
    },{等待一次:wait,只读两字节:()=>read(false),排空到暂不可用:()=>read(true)});
  });

  window.TransformerLabs.register('os-backlog', root => {
    lab(root,[['每轮发送上限',1,6,2],['策略',['持续接收','高低水位']],['轮数',2,12,10]],'每轮先接收 4 KiB 等量回复任务，再尽力发。轮末积压达 8 暂停，降到 2 恢复。只计应用队列，上游可等待。',(limit,gate,n)=>{
      let q=0,paused=false,skip=0,sent=0;
      const history=seq(n,i=>{
        const stop=paused;
        if(stop) skip++; else q+=4;
        const out=Math.min(limit,q);
        sent+=out;q-=out;
        if(gate&&q>=8) paused=true;
        if(q<=2) paused=false;
        return `<div><b>${q}</b><i style="height:${q*3}px"></i>${stop?'停':'收'}</div>`;
      });
      return ['各轮末积压（KiB）'+`<div class="os-io-queue">${history.join('')}</div>`,
        `暂停 ${skip} 轮，发送 ${sent} KiB，积压 ${q} KiB。下轮${paused?'暂停读，继续写':'可读'}。`];
    });
  });
})();
