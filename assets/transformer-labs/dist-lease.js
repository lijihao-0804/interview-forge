(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const list = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-lease"><div class="tl-controls">' +
      fields.map(([name,a,b,v]) => '<label>' + name + (typeof a === 'string'
        ? '<select>' + a.split('|').map((s,i) => '<option value="'+i+'">'+s+'</option>').join('') + '</select>'
        : ' <b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">') + '</label>').join('') +
      Object.keys(actions).map(s => '<button type="button">'+s+'</button>').join('') +
      '</div><div class="dist-view"></div><div class="tl-result" aria-live="polite"></div></div>';
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.dist-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    inputs.forEach(el => el.addEventListener('input', update));
    root.querySelectorAll('button').forEach((el,i) => el.addEventListener('click', () => {
      Object.values(actions)[i]();
      update();
    }));
    update();
  }

  window.TransformerLabs.register('dist-unlock', root => {
    mount(root,[['删除秒数',4,14,11],['释放方式','直接删除|先查再删|原子比较删除']],(t,m)=>{
      const changed=t>=8, wrong=changed&&m!==2;
      return [note('甲的租约到第 8 秒。若提前释放，乙仍在第 8 秒才申请并成功，租到 16 秒。同秒乙先执行。分步校验在第 4 秒先读到甲。')+
        bar('甲占用 0 至 '+Math.min(t,8),Math.min(t,8),16)+
        bar('乙从 8 开始，实际持有 '+(wrong?t-8:8)+' 秒',wrong?t-8:8,16,8)+
        row(box('读标识<br>'+(m===0?'省略':m===1?'甲':changed?'乙':'甲')),box('删除<br>'+(changed&&m===2?'拒绝':'执行'),wrong)),
        `乙损失 ${wrong?16-t:0} 秒租期。${wrong?'校验和删除必须在同一原子操作内。':'本次未误删。每次获取需使用独立标识。'}`];
    });
  });

  window.TransformerLabs.register('dist-renew', root => {
    mount(root,[['停顿秒数',0,15,9],['模式','自动续期|固定租期']],(p,fixed)=>{
      let end=10;
      const events=[];
      for(let t=3;t<24;t+=3){
        const paused=t>=5&&t<5+p;
        const ok=!fixed&&!paused&&t<end;
        if(ok) end=t+10;
        events.push(box(t+'<br>'+(fixed?'—':paused?'停':ok?'续':'失'),ok));
      }
      return [note('任务长 24 秒，租期 10 秒。第 5 秒起暂停，模拟每 3 秒检查一次，错过就跳过。必须在到期前续期，忽略网络延迟。')+
        row(...events)+bar('暂停区间 '+5+' 至 '+(5+p),p,31,5)+bar('租约自然截止 '+end,end,31),
        `到期时刻 ${end} 秒，任务尾部有 ${Math.max(0,24-end)} 秒失去保护。续期不能阻止暂停后旧任务继续执行。`];
    });
  });

  window.TransformerLabs.register('dist-queue', root => {
    mount(root,[['排队总人数',3,8,6],['离队者','持有者|第三位|队尾']],(n,x)=>{
      const gone=[0,2,n-1][x], wake=+(gone<n-1);
      return [note('临时顺序节点按编号升序，首位持锁。假定监听均已安装，删除一人，深色为收到事件的等待者。')+
        ['监听整个列表','仅监听直接前驱'].map((s,j)=>s+row(...list(n,i=>box(i===gone?'×':i+1,i!==gone&&i>0&&(!j||i===gone+1))))).join(''),
        `全队唤醒 ${n-1- +(gone>0)} 人，前驱监听唤醒 ${wake} 人。${gone?'首位仍持锁，后继只需重查队列。':'第二位重查后才能确认取得锁。'}`];
    });
  });

  window.TransformerLabs.register('dist-fence', root => {
    mount(root,[['到达顺序','先乙再甲|先甲再乙|只有甲'],['资源端','无检查|按已见最大代次|接管先登记新代']],(s,m)=>{
      let floor=m===2?42:40,value='初始',stale=0;
      const writes=[[42,41],[41,42],[41]][s];
      const view=writes.map(t=>{
        const pass=!m||t>=floor;
        if(pass){
          if(m) floor=t;
          value=t===41?'甲':'乙';
          if(t===41) stale++;
        }
        return row(box('写 '+t),box(pass?'接受':'拒绝',pass),box('下限 '+(m?floor:'—')),box('值 '+value));
      }).join('');
      return [note('甲 41 已过期，乙 42 已获锁。表中每行原子检查并覆盖，初始下限 40。登记模式在接管完成前先把下限升至 42。')+view,
        `旧写被接受 ${stale} 次，最终值为${value}。${m===1&&stale?'资源尚未见过 42，单靠已见最大值挡不住窗口内的旧写。':'代次用于隔离旧持有人，同代重试仍需业务去重。'}`];
    });
  });
})();
