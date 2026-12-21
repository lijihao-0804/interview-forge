(() => {
  const seq = n => Array.from({length:n}, (_,i) => i);
  const note = text => '<div class="tl-note">'+text+'</div>';
  const row = (label, cells) => '<div class="rd-at-row"><span>'+label+'</span><div>'+ (cells.join('') || '∅') +'</div></div>';
  const cell = (value, tone='') => '<span class="rd-at-cell rd-at-'+tone+'">'+value+'</span>';
  const bar = (label,value,max,tone='on') => row(label, [
    '<span class="rd-at-track"><span class="rd-at-'+tone+'" style="width:'+100*value/max+'%"></span></span>',
    '<span class="tl-num">'+value+'</span>'
  ]);

  // Keep controls mounted while the model changes, including during keyboard input.
  function lab(root, controls, render) {
    root.innerHTML = '<div class="tl-controls"></div><div class="rd-at-view"></div><div class="tl-result" role="status"></div>';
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
        label.className = 'rd-at-slider';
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

window.TransformerLabs.register('rd-counter', root => {
  let count=10,atomic=10;
  const pending=[null,null],done=[false,false],log=[];
  lab(root,['A','B'].map((x,i)=>[x+' 下一步',()=>{
    if(pending[i]===null){pending[i]=count;log.push(x+' GET '+count);}
    else {count=pending[i]+1;atomic++;done[i]=true;log.push(x+' SET '+count);}
  },()=>done[i]]),()=>[row('执行顺序',log.map(x=>cell(x,x[0]==='A'?'on':'ok')))+
    bar('拆分净增',count-10,2,'warn')+bar('INCR 净增',atomic-10,2)+
    note('初值均为 10。每完成一次 SET，对照组执行一次 INCR。'),
    `拆分结果 ${count}，原子结果 ${atomic}。`+(atomic!==count?'两次 SET 使用了相同的读数，丢失一次更新。':'每个客户端执行一次 GET、一次 SET。')]);
});

window.TransformerLabs.register('rd-lease', root => {
  let t=0,b=false,fence=100,value='初始',msg='A 已获取 30 秒租约，业务可能在过期后才结束。',released=false;
  const owner=()=>t<30&&!released?'A':b&&t<60?'B':'空';
  function submit(token){
    if(token<fence){msg=`拒绝 ${token}，下游已见过 ${fence}。`;return;}
    fence=token;value=token===101?'A':'B';msg=`下游接受 ${token}。仅凭过期时间无法拦截旧写。`;
  }
  lab(root,[['到 30 秒',()=>{t=30;msg='租约已到期，A 仍可能运行。';},()=>t===30],
    ['B 加锁',()=>{b=true;msg='B 取得新租约。下游尚未看到 102。';},()=>t!==30||b],
    ['B 写入',()=>submit(102),()=>!b],['A 写入',()=>submit(101)],
    ['A 尝试解锁',()=>{released=owner()==='A';msg=released?'A 比对成功，删除自己的锁。':'持有者不匹配，Lua 不执行 DEL。';},()=>released]],
    ()=>['<div class="rd-at-lease">'+cell(released?'A 已释放':'0–30s · A',owner()==='A'?'on':'')+
      cell('30–60s · '+(b?'B':'待申请'),b?'on':'')+
      '<span style="grid-column:'+(t===0?1:2)+'">▲ '+t+' s</span></div>'+
      row('写入资格',[cell('101 · A '+(fence>101?'×':'✓'),fence>101?'warn':'ok'),cell('102 · B '+(b?'✓':'未授予'),b?'ok':'')])+
      row(`t=${t}s`,[cell('锁 '+owner()),cell('资源 '+value,'ok'),cell('最大令牌 '+fence)])+
      note('只采样两个时刻。✓ 表示能通过下游令牌检查。解锁比对唯一持有者标识，写入由下游原子检查递增令牌。'),msg]);
});

window.TransformerLabs.register('rd-window', root => {
  lab(root,[['第二批（起点后秒数）',59,121,60]],t=>{
    const fixed=t>=60?100:0, sliding=t>=119?100:0;
    const start=Math.floor(t/60)*60;
    function band(label,left,right) {
      return row(label,[`<div class="rd-at-band"><div style="left:${left/180*100}%;width:${(right-left)/180*100}%"></div><span style="left:${5900/180}%"></span><span style="left:${t/180*100}%"></span></div>`]);
    }
    return [note('每分钟上限 100。两批各 100，橙线为第 59 秒，绿线为第二批，重合时只见绿线。蓝底为计数区间。')+
      band('固定',start,start+60)+band('滑动',Math.max(0,t-60),t)+note('横轴 0 至 180 秒，滑动窗口取 (t−60, t]。')+
      bar('固定放行',fixed,100)+bar('滑动放行',sliding,100,'ok'),
      `间隔 ${t-59} 秒。`+(fixed!==sliding?'固定窗口已经换桶，滑动窗口仍包含第一批。':fixed?'第一批已离开两个窗口。':'第一批用完两个窗口的额度。')];
  });
});

window.TransformerLabs.register('rd-bucket', root => {
  let tokens=100,t=0,last='满桶可以承受一次突发。';
  function take(n){
    const pass=Math.min(tokens,n);
    tokens-=pass;last=`放行 ${pass}，拒绝 ${n-pass}。拒绝的请求不排队。`;
  }
  function wait(n){
    t+=n;
    last=`补入 ${Math.min(100-tokens,n*10)}，超过容量的 ${Math.max(0,tokens+n*10-100)} 个令牌丢弃。`;
    tokens=Math.min(100,tokens+n*10);
  }
  lab(root,[['请求 100',()=>take(100)],['请求 20',()=>take(20)],['等 1 秒',()=>wait(1)],['等 10 秒',()=>wait(10)]],
    ()=>['<div class="rd-at-tokens" aria-hidden="true">'+
      seq(100).map(i=>'<span class="'+(i>=100-tokens?'rd-at-filled':'')+'"></span>').join('')+'</div>'+
      note(`第 ${t} 秒 · ${tokens}/100 · 每秒补充 10 枚，每次请求消耗 1 枚。`),last]);
});
})();
