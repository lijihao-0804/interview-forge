(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-ipc-cell${on?' os-ipc-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-ipc-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-ipc-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-ipc"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-ipc-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-ipc-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-pipe', root => {
    let writers=[true,true],bytes=4;
    lab(root,[],'读端一直打开。初有 4 字节，每次最多取 2 字节。下方预测下一次读，不实际挂起读者。',()=>{
      const open=writers.filter(Boolean).length;
      return [row(...writers.map((x,i)=>cell((i?'子':'父')+(x?' ↓ 写端':' × 关闭'),x)))+
        row(...seq(4,i=>cell(i<bytes?'字节':'空',i<bytes)))+line('↓ 读端'),
        `剩 ${bytes} 字节、${open} 个写端。下一次读${bytes?'返回 '+Math.min(2,bytes)+' 字节':open?'会阻塞，仍可能有数据':'返回 0，已到流末尾'}。`];
    },{取走两字节:()=>bytes=Math.max(0,bytes-2),关闭子写端:()=>writers[1]=false,关闭父写端:()=>writers[0]=false});
  });

  window.TransformerLabs.register('os-frames', root => {
    lab(root,[['每次最多读',1,8,4],['已到字节',1,9,7]],'每格一字节。每帧首字节为负载长度。已到数据一次性就绪，每次尽量多读，流仍开放。',(size,n)=>{
      const stream=[2,'A','B',3,'C','D','E',1,'F'].slice(0,n);
      let buf=[],done=[];
      const rows=seq(Math.ceil(n/size),i=>{
        const chunk=stream.slice(i*size,(i+1)*size);
        buf.push(...chunk);
        const out=[];
        while(buf.length && buf.length>buf[0]){
          const len=buf.shift();
          out.push(buf.splice(0,len).join(''));
        }
        done.push(...out);
        return row(cell(chunk.join(' ')),cell(buf.join(' ')||'空'),cell(out.join('、')||'—',out.length));
      });
      return [line('读入','暂存','交付')+rows.join(''),`读 ${rows.length} 次，交付 ${done.length} 帧。${buf.length?'当前帧还差 '+(1+buf[0]-buf.length)+' 字节。':'下一字节将是新长度。'}`];
    });
  });

  window.TransformerLabs.register('os-duplex', root => {
    lab(root,[['错误输出字节',1,16,10],['每管容量',2,10,6],['父读法',['先等标准输出','两管并行排空']]],'子进程逐字节写完错误流才写 1 字节标准输出并退出。父进程及时取走所关注的数据。图示结束或停滞时的积压。',(n,c,both)=>{
      const stuck=!both&&n>c;
      return ['错误流 · 子 → 父'+row(...seq(c,i=>cell(stuck?'满':'空',stuck)))+
        line('子'+(stuck?'等空位':'退出'),stuck?'⇄':'✓','父'+(stuck?'等标准输出':'读完'))+
        bar('已写标准输出',+!stuck,1),
        stuck?`还剩 ${n-c} 字节错误信息写不进。父等子产出，子等父释放容量。`:`共排出 ${n+1} 字节，两路都能关闭。`];
    });
  });

  window.TransformerLabs.register('os-race', root => {
    let turn=[0,0],owner=-1,used=0,locked=false,msg='每人先检查再提交。';
    function step(i){
      if(turn[i]>=2){msg='该线程已结束。';return;}
      if(owner>=0&&owner!==i){msg='锁被占用，先推进持锁者。';return;}
      if(!turn[i]){
        if(used){turn[i]=3;msg='检查发现已满，退出。';return;}
        turn[i]=1;
        if(locked) owner=i;
        msg='检查通过，尚未扣减。';
      }else{
        used++;turn[i]=2;owner=-1;msg='按检查结果提交。';
      }
    }
    lab(root,[],'一个名额，检查和提交各是一步。用下方按钮可从头比较加锁与无锁。',()=>[
      line(locked?'互斥':'无锁','剩余 '+(1-used))+turn.map((s,i)=>row(cell('甲乙'[i]+(owner===i?' 持锁':'')),...['待查','待交','领到','放弃'].map((x,j)=>cell(x,s===j)))).join(''),
      msg+` 成功 ${used} 人，${used>1?'超卖 1 格。':'未超卖。'}`],
      {推进甲:()=>step(0),推进乙:()=>step(1),加锁重演:()=>{locked=true;turn=[0,0];owner=-1;used=0;msg='锁覆盖检查和提交。';}});
  });

  window.TransformerLabs.register('os-sem', root => {
    const active=[],waiting=[];
    let msg='两个许可均可用。';
    function acquire(x){
      if(active.includes(x)||waiting.includes(x)){msg=x+' 已申请，不能重复排队。';return;}
      if(active.length<2){active.push(x);msg=x+' 获得许可。';}
      else{waiting.push(x);msg=x+' 阻塞。';}
    }
    function release(){
      if(!active.length){msg='无人可释放。';return;}
      msg=active.shift()+' 释放。';
      if(waiting.length){active.push(waiting.shift());msg+=active.at(-1)+' 获转交许可，进入就绪态。';}
    }
    lab(root,[],'许可上限 2，按申请顺序唤醒，每人最多占一份。人为安排最早获许可者先完成，获许可不代表已经运行。',()=>[
      row(...seq(2,i=>cell(active[i]||'可用',!!active[i])))+line('等待队首 →',waiting.join(' → ')||'空'),
      msg+` 可用 ${2-active.length}，阻塞 ${waiting.length}。`],
      {甲申请:()=>acquire('甲'),乙申请:()=>acquire('乙'),丙申请:()=>acquire('丙'),最早者释放:release});
  });

  window.TransformerLabs.register('os-cycle', root => {
    const held=[-1,-1],pc=[0,0],wait=[-1,-1];
    let ordered=false,tip='先各走一步。';
    function run(i){
      if(pc[i]===3){tip='已完成。';return;}
      if(pc[i]===2){
        held.fill(-1);pc[i]++;wait.fill(-1);tip='释放两锁，等待者可重试。';return;
      }
      const k=i&&!ordered?1-pc[i]:pc[i];
      if(held[k]>=0){wait[i]=held[k];tip='请求被挡住。';return;}
      held[k]=i;pc[i]++;wait[i]=-1;tip='取得锁 '+'XY'[k]+'。';
    }
    lab(root,[],'每锁一个实例。每步取一把锁，拿齐后第三步释放。默认甲取 XY、乙取 YX，统一顺序须在开始前选择。',()=>[
      line('甲 · XY',ordered?'乙 · XY':'乙 · YX')+
      '<svg class="os-ipc-graph" viewBox="0 0 240 126" role="img" aria-label="实线从锁指向持有者，虚线从等待者指向锁">'+
      held.map((owner,k)=>{
        if(owner<0) return '';
        const x=60+120*k,y=owner?106:20,dy=owner?-1:1;
        const edge=(from,to,dash)=>`<path d="M${from} ${y} H${to} v${dy*29}" fill="none" stroke="currentColor" stroke-width="2" stroke-dasharray="${dash}"/>`;
        const anchor=k?138:102;
        const holder=edge(anchor,x,'none')+`<path d="M${anchor} ${y} l${k?7:-7} -4 v8 Z" fill="currentColor"/>`;
        if(wait[1-owner]!==owner) return holder;
        return holder+`<g transform="translate(0 126) scale(1 -1)" color="var(--brand)">${edge(anchor,x,'4 3')}<path d="M${x} ${y+29*dy} l-4 ${-7*dy} h8 Z" fill="currentColor"/></g>`;
      }).join('')+
      '<g fill="currentColor" text-anchor="middle"><text x="120" y="25">甲</text><text x="120" y="111">乙</text><text x="60" y="68">X</text><text x="180" y="68">Y</text></g></svg>'+
      '实线指向持锁者，虚线指向申请的锁。'+
      pc.map((p,i)=>line('甲乙'[i],wait[i]>=0?'等待 → '+'甲乙'[wait[i]]:['未开始','持一锁','持两锁','已完成'][p])).join(''),
      wait.every(x=>x>=0)?'甲 → 乙 → 甲，2 条等待边成环，双方都无法释放。':tip+' 等待边 '+wait.filter(x=>x>=0).length+' 条。'],
      {推进甲:()=>run(0),推进乙:()=>run(1),统一锁序:()=>{if(pc.every(p=>!p)){ordered=true;tip='都先取 X。';}else tip='请先重置再选择锁序。';}});
  });

  window.TransformerLabs.register('os-bank', root => {
    lab(root,[['申请者',['P0','P1','P2']],['申请份数',0,4,1]],'总量 10，初占 3、2、2。试分配后按编号选首个尚需不超过余额者，模拟完成并归还。',(who,n)=>{
      const max=[7,5,8],alloc=[3,2,2],done=[];
      const error=n>max[who]-alloc[who]?'超过声明上限':n>3?'余额不足':'';
      if(!error) alloc[who]+=n;
      let work=error?3:3-n;
      const need=max.map((v,i)=>v-alloc[i]);
      let view=line('任务','上限','占用','尚需')+alloc.map((a,i)=>row(cell('P'+i,i===who),cell(max[i]),cell(a),cell(need[i],need[i]<=work))).join('')+bar('初始可用',work,10);
      if(error) return [view,error+'，未试分配。'];
      while(done.length<3){
        const i=need.findIndex((x,j)=>x<=work&&!done.includes(j));
        if(i<0) break;
        done.push(i);
        work+=alloc[i];
        view+=bar('P'+i+' 归还后',work,10);
      }
      return [view,done.length===3?'安全，可按 '+done.map(i=>'P'+i).join(' → ')+' 完成。':'余量 '+work+' 无法再满足任何剩余任务的最大需求。回滚试分配，不安全不等于已经死锁。'];
    });
  });
})();
