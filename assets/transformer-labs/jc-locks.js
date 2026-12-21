(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i)).join('');
  const box = (label, active=false) => `<span class="jc-cell${active?' jc-on':''}">${label}</span>`;
  const lane = (label, content) => `<div class="jc-line"><b>${label}</b><div>${content || '—'}</div></div>`;
  const chain = (...items) => items.map(v => box(v)).join(' → ');
  const slots = (n, used, f=i=>i+1) => seq(n, i=>box(i<used?f(i):'·',i<used));

  // 保留控件焦点。选择项传序号，动作按钮只改变本次挂载的局部状态。
  function lab(root, fields, draw, actions={}) {
    root.innerHTML = `<div class="jc-locks"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
      `<label>${name} ${Array.isArray(a)
        ? '<select>'+a.map((t,i)=>'<option value="'+i+'">'+t+'</option>').join('')+'</select>'
        : '<b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">'}</label>`
    ).join('')}${Object.keys(actions).map(t=>'<button type="button">'+t+'</button>').join('')}</div>
    <div class="jc-view"></div><div class="tl-result" aria-live="polite"></div><div class="tl-note"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    const buttons = [...root.querySelectorAll('button')];
    function update() {
      const [graph, result, note, disabled=[]] = draw(...inputs.map(el=>{
        if(el.type==='range') el.previousElementSibling.textContent=el.value;
        return Number(el.value);
      }));
      root.querySelector('.jc-view').innerHTML=graph;
      root.querySelector('.tl-result').textContent=result;
      root.querySelector('.tl-note').textContent=note;
      buttons.forEach((el,i)=>el.disabled=disabled[i]||false);
    }
    inputs.forEach(el=>el.addEventListener('input',update));
    buttons.forEach((el,i)=>el.addEventListener('click',()=>{ Object.values(actions)[i](); update(); }));
    update();
  }

  window.TransformerLabs.register('jc-monitor', root => {
    let owner='甲',wait=false,blocked=false,n=0
    lab(root,[],()=>[
      lane('监视器',box(owner||'空闲',owner))+lane('等待集',wait?box('甲'): '')+lane('重新竞争',blocked?box('甲 → 监视器',true):''),
      `已完成 ${n} 次等待。${blocked?'通知只让甲有资格重新竞争。':wait?'甲已释放监视器。':'调用等待和通知都要先持锁。'}`,
      '单个等待者，忽略中断和意外唤醒。乙也可以不通知就退出。',[owner!=='甲',!!owner,owner!=='乙'||!wait,owner!=='乙',!!owner||!blocked]
    ],{'甲等待':()=>{owner='';wait=true},'乙进入':()=>owner='乙','乙通知':()=>{wait=false;blocked=true},'乙退出':()=>owner='','甲重获':()=>{owner='甲';blocked=false;n++}})
  });

  window.TransformerLabs.register('jc-cas', root => {
    lab(root,[['线程数',2,12,8],['独立槽数',1,4,1]],(n,k)=>{
      let fails=0,graph=''
      for(let r=0;r<Math.ceil(n/k);r++){
        const left=n-r*k,wins=Math.min(k,left)
        fails+=left-wins
        graph+=lane(`第 ${r+1} 轮`,seq(left,i=>box((i%k+1)+(i<k?'✓':'×'),i<k)))
      }
      return [graph,`${n} 次成功，${fails} 次失败，共 ${n+fails} 次比较。单槽同拍基线失败 ${n*(n-1)/2} 次。`,
        '线程轮流分到各槽，每轮先同时读再比较并交换。每槽仅首人成功，其余下轮重读。数字是槽号，分槽求和不提供原子快照。']
    })
  });

  window.TransformerLabs.register('jc-aba', root => {
    lab(root,[['引用变更次数',0,6,2],['比较依据',['只比引用','引用和版本']]],(n,v)=>{
      const ok=n%2===0&&(!v||!n)
      return [lane('初始快照',box('甲 · 0'))+lane('其他线程',seq(n+1,i=>(i?' → ':'')+box('甲乙'[i%2]+' · '+i,i===n)))+
        lane('尝试改成丙',box(ok?'✓ 成功':'× 拒绝',ok)),
        `中途发生 ${n} 次变更。${ok&&n?'旧引用再次相同，变更历史被漏掉。':ok?'快照仍有效。':'需要重新读取并判断业务条件。'}`,
        '甲和乙各代表同一个固定对象，点后是版本。假设每次更新都递增版本且不回绕。']
    })
  });

  window.TransformerLabs.register('jc-aqs', root => {
    let depth=1,owner='甲',q=['乙','丙'],arrived=false
    lab(root,[['获取方式',['公平加锁','非公平加锁']]],()=>[
      lane('持有者',box(owner||'空闲',depth)+slots(4,depth,()=>'+1'))+
      lane('同步队列',box('头结点')+q.map((t,i)=>' → '+box(t,!depth&&!i)).join('')),
      `同步状态 ${depth}，排队 ${q.length} 人。${!depth&&!q.length?'锁空闲，无人等待。':depth?'只有持有者可以重入。':'释放完成，唤醒不等于获得锁。'}`,
      '只画有效等待者。非公平模式下，丁若在空档到达就模拟抢占成功。切换只影响后续获取。',[!depth||depth===4,!depth,!!depth||!q.length,arrived]
    ],{'持有者重入':()=>depth++,'释放一层':()=>{if(--depth===0)owner=''},'队首获取':()=>{owner=q.shift();depth=1},'丁到达':()=>{
      arrived=true
      if(depth||(!Number(root.querySelector('select').value)&&q.length))q.push('丁')
      else {owner='丁';depth=1}
    }})
  });

  window.TransformerLabs.register('jc-condition', root => {
    let c=['甲','乙','丙'],q=['丁'],owner='戊'
    lab(root,[],()=>[
      lane('条件队列',chain(...c))+lane('转移方向','↓ 通知后追加到队尾')+lane('同步队列',chain(...q))+lane('锁',box(owner,true)),
      `条件等待 ${c.length} 人，等锁 ${q.length} 人。${c.length&&!q.length?'若直接退出，剩余等待者可能一直等下去。':'被通知者须重新持锁后才能从等待调用返回。'}`,
      '公平可重入锁，等待深度为一。每次交接合并释放和队首成功获取，忽略取消。',[!c.length,!c.length,!q.length]
    ],{'持锁者通知一人':()=>q.push(c.shift()),'通知全部':()=>q.push(...c.splice(0)),'交接锁':()=>owner=q.shift()})
  });

  window.TransformerLabs.register('jc-rw', root => {
    let r=false,b=false,w=false,msg='初始锁空闲'
    lab(root,[],()=>[
      lane('共享读',box('甲',r)+box('乙',b))+lane('独占写',box('甲',w))+lane('状态拆分',`<div class="jc-bits">${[+r + +b,+w].map((v,j)=>'<div>'+(j?'低位写 ':'高位读 ')+v+'<div>'+seq(16,i=>'<i data-bit="'+((v>>(15-i))&1)+'"></i>')+'</div></div>').join('')}</div>`),
      `${msg}。当前共有 ${+r + +b + +w} 份锁。`,'使用非阻塞尝试，每种锁每人最多持一份，读锁和写锁的计数各占 16 位。高低位按可重入读写锁的常见实现展示。',[w,r,b,!w,!r,!b]
    ],{'甲取写':()=>{w=!r&&!b;msg=w?'写入获准':'读锁未清空，即使只有自己也不能直接升级'},'甲取读':()=>{r=true;msg=w?'写入者可同时取读锁':'读锁获准'},'乙取读':()=>{b=!w;msg=b?'乙可读':'甲仍持写，乙失败'},'甲放写':()=>{w=false;msg=r?'已降级，读保护连续':'写锁释放'},'甲放读':()=>{r=false;msg='甲释放读锁'},'乙放读':()=>{b=false;msg='乙释放读锁'}})
  });

  window.TransformerLabs.register('jc-stamp', root => {
    lab(root,[['写入窗口',['读完横坐标后','取戳之前','读完两项后','校验之后']],['失败处理',['加读锁重读','忽略校验']]],(p,m)=>{
      const t=[2,0,3,4][p],steps=['取戳','读横','读纵','校验']
      steps.splice(t,0,'写入')
      const invalid=t>0&&t<4,x=t<2?1:0,y=t<3?1:0
      return [lane('顺序',chain(...steps))+lane('局部副本',box(`(${x}, ${y})`,x!==y))+lane('校验',box(invalid?'失败':'通过',!invalid)),
        `最终返回 ${invalid&&!m?'(1, 1)':`(${x}, ${y})`}。${invalid?'取戳后发生过写，即使数值碰巧一致也要重读。':'校验只覆盖取戳到验证之间。'}`,
        '写者在写锁内一次把 (0, 0) 改成 (1, 1)，写入窗口不与单次读取重叠。']
    })
  });
})();
