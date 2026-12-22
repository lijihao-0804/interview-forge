(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-cpu-cell${on?' os-cpu-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-cpu-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-cpu-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-cpu"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-cpu-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-cpu-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-clocks', root => {
    lab(root,[['就绪等待',1,10,2],['等盘',1,12,5],['期限',4,20,9]],'单线程串行，单位毫秒。两段计算分别用 1 和 2 毫秒，恰好按时算成功。',(q,d,t)=>{
      let end=0,phase='';
      const path=[q,1,d,2].map((x,i)=>{
        const label=['排队','算','等盘','算'][i],late=end<=t && end+x>t;
        end+=x;
        if(late) phase=label;
        return cell(label+'<br>'+x,late,x);
      });
      return [row(...path)+bar('经过时间',end,25)+bar('占用处理器',3,25),
        `耗时 ${end} 毫秒，处理器占比 ${(300/end).toFixed(1)}%。${phase?'在「'+phase+'」阶段超期，晚了 '+(end-t):'还剩 '+(t-end)} 毫秒。`];
    });
  });

  window.TransformerLabs.register('os-syscall', root => {
    lab(root,[['已消费字节',1,16,5],['预读字节',1,8,4]],'文件足够长，用户缓冲初始为空，每次 read 足量返回，不计打开和关闭。',(n,b)=>{
      const k=Math.ceil(n/b);
      return [seq(k,i=>row(cell('读 '+(i+1)),...seq(b,j=>cell(i*b+j<n?'取':'余',i*b+j<n)))).join(''),
        `调用 read 共 ${k} 次，跨特权边界 ${2*k} 次。再取 ${k*b-n} 字节仍可留在用户态。`];
    });
  });

  window.TransformerLabs.register('os-trap', root => {
    lab(root,[['入口',['系统调用','设备中断','可修复缺页']],['调度',['继续甲','先运行乙']],['甲的指令号',1,8,4]],'指令等长。中断在该指令结束后到达，缺页在执行中发生。处理完才决定调度，乙从 20 开始，之后交还甲。',(cause,sw,pc)=>{
      const next=pc+Number(cause!==2);
      return [line('用户态甲 · '+pc,'↓','保存 '+next)+row(cell('内核'),cell(['同步服务','异步应答','补页'][cause],true),cell('返回路径'))+
        (sw?line('乙 · 20','→','再次调度'):'')+row(cell('甲恢复 · '+next,true)),
        `一次内核入口，${sw*2} 次任务切换（计到甲恢复）。${cause===2?'故障指令尚未完成，原位重试。':'甲从下一条继续。'}`];
    });
  });

  window.TransformerLabs.register('os-switch', root => {
    lab(root,[['运行段数',2,10,6],['每段微秒',10,200,50],['交替对象',['同进程线程','不同进程']]],'两任务轮流执行。假设保存和恢复共 2 微秒，换地址空间另加 3 微秒，忽略缓存效应与首尾开销。',(n,q,p)=>{
      const cost=(n-1)*(2+3*p);
      return [row(...seq(n,i=>cell(i%2?'乙':'甲',i%2)))+line('保存寄存器、栈指针',p?'切换页表根':'共用页表','恢复对方现场')+
        bar('有效计算（微秒）',n*q,n*q+cost)+bar('交接（微秒）',cost,n*q+cost),
        `交接 ${n-1} 次，换地址空间 ${p*(n-1)} 次。总耗时 ${n*q+cost} 微秒，交接占 ${(100*cost/(n*q+cost)).toFixed(1)}%。`];
    });
  });

  window.TransformerLabs.register('os-schedule', root => {
    lab(root,[['策略',['先来先服务 FCFS','短作业优先 SJF','轮转 RR']],['轮转片长',1,5,2],['甲需求',3,8,5]],'毫秒，零开销。甲乙丙在 0、1、2 到达，乙丙需 3、1。短作业非抢占，同长先到先跑。片尾先纳入新到者。每格 1 毫秒，竖线为调度边界。',(mode,q,a)=>{
      const burst=[a,3,1],left=burst.slice(),start=[],finish=[],queue=[],blocks=[];
      let t=0,next=0;
      function arrive(){while(next<3 && next<=t) queue.push(next++);}
      arrive();
      while(queue.length){
        if(mode===1) queue.sort((i,j)=>left[i]-left[j]||i-j);
        const i=queue.shift(),len=Math.min(left[i],mode===2?q:Infinity);
        start[i]??=t;
        blocks.push(seq(len,j=>`<span class="os-cpu-slot" data-job="${i}" data-first="${+!j}">${'甲乙丙'[i]}<br>${t+j}</span>`).join(''));
        t+=len;
        left[i]-=len;
        arrive();
        if(left[i]) queue.push(i); else finish[i]=t;
      }
      const sums=[0,0,0];
      const rows=burst.map((b,i)=>{
        const metrics=[start[i]-i,finish[i]-i-b,finish[i]-i];
        metrics.forEach((v,j)=>sums[j]+=v);
        return line('甲乙丙'[i],finish[i],...metrics);
      });
      return ['格下为起点，终点 '+t+row(...blocks)+line('任务','完成','响应','等待','周转')+rows.join(''),
        `平均响应、等待、周转分别为 ${sums.map(s=>(s/3).toFixed(2)).join('、')} 毫秒。周转＝完成−到达，等待＝周转−需求。`];
    });
  });

  window.TransformerLabs.register('os-cow', root => {
    const frames=seq(100,i=>[i,i]),values=seq(100,()=>[0,0]);
    let copies=0,writes=0,page=0;
    function write(i){
      const pair=frames[page];
      if(pair[0]===pair[1]) pair[i]=100+copies++;
      values[page][i]++;
      writes++;
    }
    lab(root,[['页号',1,100,17]],'刚 fork，100 个私有匿名页，每页 4 KiB。仅父子引用，独占后可原地写，每次把页内计数加一。忽略页表。',n=>{
      page=n-1;
      const pair=frames[page];
      return [line('映射','页框','计数')+pair.map((f,i)=>line(i?'子':'父',f,values[page][i])).join('')+
        line('共享 '+(100-copies),'已分离 '+copies)+
        '<div class="os-cpu-pages">'+frames.map(([a,b],i)=>
          `<i data-split="${a!==b}" data-current="${page===i}"></i>`).join('')+'</div>'+
        '每格一页，按行从左至右。实心为已分离，外框标出当前页。',
        `本页${pair[0]===pair[1]?'仍共享':'已隔离'}。写 ${writes} 次，复制 ${copies} 页，数据占用 ${400+4*copies} KiB。`];
    },{父写:()=>write(0),子写:()=>write(1)});
  });
})();
