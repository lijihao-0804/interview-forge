(() => {
  'use strict';
  const list = (n, fn) => Array.from({length:n}, (_,i) => fn(i));
  const note = s => `<div class="tl-note">${s}</div>`;
  const row = (...xs) => `<div class="vm-row">${xs.join('')}</div>`;
  const box = (s,k=0) => `<span class="vm-k${k}">${s}</span>`;
  const grid = (n,xs) => `<div class="vm-grid" style="--vm-cols:${n}">${xs.join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="vm-memory">
      <div class="tl-controls">${fields.map(([name,a,b,v]) =>
        `<label>${name} ${Array.isArray(a)
          ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`
      ).join('')}</div>
      <div class="vm-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.vm-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('vm-frames', root => {
    mount(root,[['实参 x',1,9,4],['已执行指令数',0,6,3]],(x,t)=>{
      const ops=['iload_0','invokestatic add','iload_0','iconst_1','iadd','ireturn'];
      const active=t>=2&&t<6;
      const frame=(name,stack,k)=>row(box(name,k),box('局部 0<br>'+x),box('操作数栈<br>'+stack,k));
      return [note('静态方法调用 add(x) = x + 1。下划线标出已执行指令，栈顶帧在上。')+
        grid(2,ops.map((op,i)=>box((i+1)+' '+op,i<t?1:0)))+
        (active?frame('add',['空',x,x+'，1',x+1][t-2],1):'')+
        frame('调用者',t===1?x:t===6?x+1:'空',active?0:2),
        `当前 ${1+Number(active)} 帧。`+(active?'调用者暂停，实参已传到被调方法的局部变量表。':t===6?'被调帧弹出，返回值 '+(x+1)+' 压入调用者栈。':'调用前先把局部变量加载到操作数栈。')];
    });
  });

  window.TransformerLabs.register('vm-depth', root => {
    mount(root,[['剩余栈 KiB',8,64,32],['单帧 KiB',1,6,3],['请求层数',1,32,12]],(s,f,n)=>{
      const limit=Math.floor(s/f), used=Math.min(n,limit)*f;
      return [note('假设每帧等大，已扣除保护区；每格 1 KiB，交替颜色分帧。真实帧大小受编译方式影响。')+
        grid(8,list(s,i=>box(i<used?1+Math.floor(i/f):'·',i<used?1+Math.floor(i/f)%2:0))),
        `最多 ${limit} 层，剩余 ${s-used} KiB。`+(n>limit?`第 ${limit+1} 层压栈失败，触发 StackOverflowError。`:'请求可容纳。')];
    });
  });

  window.TransformerLabs.register('vm-tlab', root => {
    mount(root,[['每块字节数',['64','96','128']],['分配次数',1,8,5]],(p,n)=>{
      const cap=[64,96,128][p], blocks=[[]], direct=[];
      const sizes=[24,32,16,112,24,48,16,32].slice(0,n);
      sizes.forEach((s,i)=>{
        if(s>cap) return direct.push(i+1);
        if(blocks.at(-1).length*8+s>cap) blocks.push([]);
        blocks.at(-1).push(...Array(s/8).fill(i+1));
      });
      const waste=blocks.slice(0,-1).reduce((a,b)=>a+cap-b.length*8,0);
      return [note('单线程，大小已对齐。放不下就换块，超过整块才走共享堆，忽略实际慢路径策略。每格 8 字节，数字为请求号。')+
        row(...sizes.map((s,i)=>box((i+1)+'号 '+s,direct.includes(i+1)?3:1)))+
        blocks.map((b,j)=>grid(8,list(cap/8,i=>box(b[i]||'·',b[i]?1+b[i]%2:j<blocks.length-1?3:0)))).join(''),
        `领块 ${blocks.length} 次，尾部弃用 ${waste} 字节，当前指针偏移 ${blocks.at(-1).length*8}。绕过 TLAB ${direct.length} 次（斜纹请求）。`];
    });
  });

  window.TransformerLabs.register('vm-layout', root => {
    mount(root,[['类型指针',['压缩 4 字节','普通 8 字节']],['int 字段数',0,8,2],['对齐',['8 字节','16 字节']]],(p,n,a)=>{
      const h=12+4*p, raw=h+4*n, align=8<<a, size=Math.ceil(raw/align)*align;
      return [note('传统 64 位 HotSpot 普通对象，无继承字段，未启用紧凑对象头。每格 4 字节，从偏移 0 排起。')+
        grid(align/4,list(size/4,i=>box(i<2?'标记':i<h/4?'类型':i<raw/4?'整型 '+(i-h/4+1):'补齐',i<h/4?1:i<raw/4?2:3))),
        `对象头 ${h} + 字段 ${4*n} + 填充 ${size-raw} = ${size} 字节。百万实例约 ${(size*1e6/1048576).toFixed(1)} MiB。`];
    });
  });

  window.TransformerLabs.register('vm-handles', root => {
    mount(root,[['引用数',1,6,3],['寻址',['直接指针','句柄']],['对象位置',['原址 40','搬到 96']]],(n,h,m)=>{
      const addr=m?96:40;
      return [note('只计对象地址更新和定位跳数，假定所有引用都立即修正。')+
        grid(3,list(n,i=>box(`引用${i+1}<br>→ ${h?'H':addr}`,m&&!h?2:0)))+
        (h?row(box('↓ 句柄 H → '+addr,m?2:1)):'')+row(box('↓ 对象地址 '+addr,1)),
        `读取需 ${1+h} 跳，本次搬迁已改写 ${m?(h?1:n):0} 个地址槽。`];
    });
  });
})();
