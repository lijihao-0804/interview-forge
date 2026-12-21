(() => {
  const seq = n => Array.from({length:n}, (_,i) => i);
  const note = text => '<div class="tl-note">'+text+'</div>';
  const row = (label, cells) => '<div class="rd-ev-row"><span>'+label+'</span><div>'+ (cells.join('') || '∅') +'</div></div>';
  const cell = (value, tone='') => '<span class="rd-ev-cell rd-ev-'+tone+'">'+value+'</span>';
  const bar = (label,value,max,tone='on') => row(label, [
    '<span class="rd-ev-track"><span class="rd-ev-'+tone+'" style="width:'+100*value/max+'%"></span></span>',
    '<span class="tl-num">'+value+'</span>'
  ]);

  // Keep controls mounted while the model changes, including during keyboard input.
  function lab(root, controls, render) {
    root.innerHTML = '<div class="tl-controls"></div><div class="rd-ev-view"></div><div class="tl-result" role="status"></div>';
    const [panel,view,result] = root.children;
    const inputs = controls.map(([name,min,max,start,step]) => {
      const action = typeof min === 'function';
      const el = document.createElement(action ? 'button' : 'input');
      if (action) {
        el.type = 'button';
        el.textContent = name;
        el.onclick = () => { min(); draw(); };
        panel.append(el);
      } else {
        Object.assign(el,{type:'range',min,max,step:step||1,value:start});
        const label = document.createElement('label');
        label.className = 'rd-ev-slider';
        const caption = document.createElement('span');
        label.append(caption,el);
        panel.append(label);
        el.oninput = draw;
      }
      return el;
    });
    function draw() {
      const values = inputs.map((el,i) => {
        if (el.type === 'range') {
          el.parentNode.firstChild.textContent = controls[i][0]+' '+el.value;
          return +el.value;
        }
        const [, ,disabled,pressed] = controls[i];
        if (disabled) el.disabled = disabled();
        if (pressed) el.setAttribute('aria-pressed',pressed());
      });
      const [html,message] = render(...values);
      view.innerHTML = html;
      result.textContent = message;
    }
    draw();
  }

window.TransformerLabs.register('rd-pub', root => {
  let online=true,n=0;
  const got=new Set();
  const lane=(title,test)=>row(title,seq(n).map(i=>cell(test(i)?i+1:'×',test(i)?'ok':'warn')));
  lab(root,[['B 在线',()=>{online=!online;},null,()=>online],
    ['发布进度',()=>{if(online)got.add(n);n++;},()=>n===8]],()=>[
    lane('订阅 A',()=>true)+lane('订阅 B',i=>got.has(i))+
    note('按发布顺序展示最近这轮的 8 个位置。× 为错过，历史仅供对照。'),
    `B 当前${online?'在线':'离线'}，漏收 ${n-got.size} 条。重新订阅只会收到新通知，最新状态需另行查询。`]);
});

window.TransformerLabs.register('rd-pel', root => {
  let owner='',age=0,dead=false,saved=false,ack=false,attempted=false,msg='任务已 XADD，尚未投递。';
  const active=()=>owner&&!dead&&!ack;
  lab(root,[
    ['A 领取',()=>{owner='A';msg='XREADGROUP 把消息登记到本组 PEL。';},()=>!!owner],
    ['执行并落库',()=>{msg=saved?'任务 ID 命中唯一记录，跳过重复写入。':'提交成功。此时宕机，接管后会重复投递。';saved=attempted=true;},()=>!active()||attempted],
    ['A 宕机',()=>{dead=true;msg='未确认记录仍属于 A。';},()=>owner!=='A'||dead||ack],
    ['等 60 秒',()=>{age=60;msg='达到空闲阈值，不会自动转移。';},()=>!owner||age>0||ack],
    ['B 接管',()=>{owner='B';dead=attempted=false;age=0;msg='XAUTOCLAIM 转移归属，重新检查任务结果。';},()=>!dead||age<60],
    ['XACK',()=>{ack=true;msg='PEL 清空，Stream 条目仍在。';},()=>!active()||!attempted]
  ],()=>[row('eval:tasks',[cell('任务 001','on')])+row('本组 PEL',owner&&!ack?[cell(`001 → ${owner}`,dead?'warn':'on'),cell(`空闲 ${age}s`)]:[])+
    '<div class="rd-ev-workers">'+['A','B'].map(x=>{
      const has=owner===x&&!ack;
      const state=x==='A'&&(dead||owner==='B')?'失联':has?'↓ 001':owner===x&&ack?'已确认':'待命';
      return cell('Worker '+x+'<br/>'+state,state==='失联'?'warn':has?'on':'');
    }).join('')+'</div>'+
    row('数据库',saved?[cell('001 ✓','ok')]:[])+note('仅在确认 A 失联后才尝试接管。本例让当前消费者核验落库后再 ACK。'),msg]);
});

window.TransformerLabs.register('rd-rag', root => {
  let admin=true,v=1,msg='初始缓存来自管理员的 V1 检索。';
  const key=()=>`kb1:${v}:${admin?'管理':'访客'}:q`;
  const docs=()=>`公开 V${v}`+(admin?' + 内部':'');
  const cache=new Map([[key(),docs()]]);
  const old=docs();
  lab(root,[['管理员',()=>{admin=!admin;msg='权限范围改变。';},null,()=>admin],
    ['切换版本',()=>{v=3-v;msg='索引版本改变。';}],
    ['回源并缓存',()=>{cache.set(key(),docs());msg='已按当前权限和版本回填。';},()=>cache.has(key())]],()=>[
    note('固定知识库 kb1、检索配置和 Query 摘要 q，仅改变两项。假设每个版本都有公开与内部文档。')+
    row('仅 q',[cell(old,docs()===old?'ok':'warn')])+
    row('完整 Key',[cell(key(),'on'),cell(cache.get(key())||'未命中',cache.has(key())?'ok':'')])+
    row('已存分区',[...cache.keys()].map(x=>cell(x,x===key()?'on':''))),
    msg+(!admin?'仅按 q 命中会泄露内部文档。':v===2?'仅按 q 会读到旧索引。':'原始结果适用于当前查询。')]);
});

window.TransformerLabs.register('rd-quota', root => {
  let holds=0,used=0,settled=false,msg='每次先原子检查并预留 4000。';
  const free=()=>10000-used-holds;
  let next=0;
  lab(root,[['预留下一笔',()=>{
    if(free()<4000){msg='余额不足，拒绝 '+ 'ABC'[next]+'。';return;}
    msg='已预留 '+ 'ABC'[next++];holds+=4000;
  },()=>next===3],['结算 A',()=>{used=1800;holds-=4000;settled=true;msg='A 实耗 1800，退还 2200。';},()=>!next||settled]],
    ()=>['<div class="rd-ev-budget" aria-hidden="true">'+[free(),holds,used].map(x=>'<span style="width:'+x/100+'%"></span>').join('')+'</div>'+
      row('Token',[cell('可用 <b>'+free()+'</b>','ok'),cell('预留中 <b>'+holds+'</b>','on'),cell('已消耗 <b>'+used+'</b>','warn')])+
      row('请求',seq(3).map(i=>cell('ABC'[i]+(i>=next?' 待申请':!i&&settled?' 已结算':' 已预留'),i<next?'on':'')))+
      note('总预算 10000，本轮不刷新。三项之和保持不变。'),msg]);
});

window.TransformerLabs.register('rd-delay', root => {
  const queue=[['A',2],['B',5],['C',5]],stream=[];
  let now=0,msg='score 为下一次执行的秒数。';
  function move(id){
    const due=queue.filter(x=>x[1]<=now);
    stream.push(...queue.splice(0,due.length));
    msg=`调度器 ${id} 原子转移 ${due.length} 条。另一调度器不会再看到已移走的成员。`;
  }
  lab(root,[['前进 1 秒',()=>{now++;msg='时间前进只改变到期资格。';},()=>now===5],['调度器 1',()=>move(1)],['调度器 2',()=>move(2)]],()=>[
    row('时间 / 秒',seq(6).map(i=>cell(i,i===now?'on':'')))+
    row('ZSet',queue.map(([x,d])=>cell(`${x} · ${d}${d<=now?' 到期':''}`,d<=now?'warn':'')))+
    row('Stream',stream.map(([x])=>cell(x,'ok')))+note('每次脚本取全部到期成员，假设脚本执行成功。这里只演示转移，不含消费确认。'),msg]);
});
})();
