(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-undo"><div class="tl-controls">' +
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

  window.TransformerLabs.register('dist-reserve', root => {
    let state='空', cancelled=false, trail=[];
    function send(event) {
      trail=[...trail,event].slice(-4);
      if(event==='预留'&&state==='空') state='冻结';
      if(event==='确认'&&state==='冻结') state='扣款';
      if(event==='取消'&&state!=='扣款'){ state='取消'; cancelled=true; }
      if(event==='清理'&&state==='取消') state='空';
    }
    mount(root,[],()=>{
      const index=state==='冻结'?1:state==='扣款'?2:0;
      return [note('同一分支，初始 100 元，预留 30 元。每步原子执行，确认只接受冻结态。清理仅删除取消墓碑。')+
        row(...(trail.length?trail:['等待指令']).map(s=>box(s)))+
        '<div class="dist-wallet">'+(index?'<div>70</div><div>30</div>':'<div>100</div>')+'</div>'+
        row(...['可用','冻结','已扣'].map((s,i)=>box(s+' '+(i===index?i?30:100:i?0:70),i===index))),
        `分支记录为${state}。${cancelled&&index?'已取消的请求复活了！资金总和仍是 100，却违反终态约束。':cancelled&&state==='空'?'拒绝迟到请求的证据已删除。':'重复指令不会重复划款，空取消也要留下记录。'}`];
    },Object.fromEntries(['预留','确认','取消','清理'].map(s=>[s,()=>send(s)])));
  });

  window.TransformerLabs.register('dist-saga', root => {
    mount(root,[['失败步骤','出票|扣款|占座|无失败'],['退款响应','成功|明确失败|响应丢失']],(p,r)=>{
      const n=[2,1,0,3][p], refund=n===2;
      return [note('每步单独提交。失败步无副作用，按逆序补偿，退款未确认就暂停释放。')+
        row(...['占座','扣款','出票'].map((s,i)=>box(s+'<br>'+(i<n?'完成':i===n?'失败':'未执行'),i<n)))+
        row(box(n===1||refund&&!r?'已释放':refund?'待释放':'—'),box(refund?['已退款','退款失败','退款未知'][r]:'—',refund),box(n===3?'保留':'← 回退')),
        `正向提交 ${n} 步，未确认的补偿 ${refund&&r?2:0} 步。${refund&&r===2?'按退款单查证，不能新开一笔。':refund&&r?'保存进度，重试退款。':'补偿保留历史流水，外部曾经看见的扣款不会消失。'}`];
    });
  });

  window.TransformerLabs.register('dist-outbox', root => {
    mount(root,[['本地写入','分两次提交|同一事务'],['断电点','写订单后|待办提交后|发送后未标记|已标记'],['恢复补扫','执行|关闭']],(atomic,p,off)=>{
      const order=p>0||!atomic, pending=p>0&&p<3, sent=+(p>=2)+ +(pending&&!off);
      return [note('写订单后指第一条语句结束。转发器先成功投递再标记，恢复最多补扫一次。')+
        row(box('订单<br>'+(order?'有':'无'),order),box('待办<br>'+(pending?'未标记':p?'已标记':'无'),pending))+
        row(box('断电前 '+Number(p>=2)),box(off?'未补扫':'补扫发送 '+Number(pending),pending&&!off)),
        `共投递 ${sent} 次。${!order?'订单也已回滚，可按原意图重试。':!p?'订单孤立，补扫找不到事件。':sent>1?'已发未标记导致重投，消费端需要去重。':!sent?'仍有待办等待恢复。':'事件已送达。'}`];
    });
  });

  window.TransformerLabs.register('dist-image', root => {
    mount(root,[['旁路增加（元）',0,50,20],['回滚方式','核对后镜像|直接覆盖']],(x,force)=>{
      const stop=x&&!force, end=stop?70+x:100;
      return [note('简化 Seata AT。初值 100，局部扣除 30 后提交。旁路写绕过全局锁，假定无其他并发，仅校验余额列。')+
        row(box('前镜像<br>100'),box('后镜像<br>70'),box('当前<br>'+(70+x),x!==0))+
        bar('理想撤销后 '+(100+x),100+x,150)+bar('本次余额 '+end,end,150),
        stop?'当前值与后镜像冲突，暂停自动覆盖，仍待撤销 30 元。':`恢复到 100 元，丢失旁路增量 ${x} 元。数值相同也不能排除中间曾有修改。`];
    });
  });
})();
