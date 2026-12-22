(() => {
  const seq = n => Array.from({length:n}, (_,i) => i);
  const note = text => '<div class="tl-note">'+text+'</div>';
  const row = (label, cells) => '<div class="rd-ha-row"><span>'+label+'</span><div>'+ (cells.join('') || '∅') +'</div></div>';
  const cell = (value, tone='') => '<span class="rd-ha-cell rd-ha-'+tone+'">'+value+'</span>';
  const bar = (label,value,max,tone='on') => row(label, [
    '<span class="rd-ha-track"><span class="rd-ha-'+tone+'" style="width:'+100*value/max+'%"></span></span>',
    '<span class="tl-num">'+value+'</span>'
  ]);

  // Keep controls mounted while the model changes, including during keyboard input.
  function lab(root, controls, render) {
    root.innerHTML = '<div class="tl-controls"></div><div class="rd-ha-view"></div><div class="tl-result" role="status"></div>';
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
        label.className = 'rd-ha-slider';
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

window.TransformerLabs.register('rd-disk', root => {
  let n=2,rdb=1,aof=1,off=false;
  lab(root,[['INCR',()=>n++,()=>off||n===8],['完成快照',()=>{rdb=n;},()=>off||rdb===n],
    ['AOF fsync',()=>{aof=n;},()=>off||aof===n],['模拟断电',()=>{off=true;},()=>off]],()=>{
    const lane=(label,k,log=false)=>row(label,seq(n).map(i=>cell(log?'+1':i+1,i<k?(log||i===k-1?'ok':''):'warn')));
    return [note('初值 0。对照两套独立实例，按最坏情况丢弃未同步日志。快照取点击时的完整状态。')+
      row(off?'断电前':'内存',seq(n).map(i=>cell(i+1,'on')))+lane('RDB 状态',rdb)+lane('AOF 日志',aof,true)+
      note('绿色为恢复依据，橙线为断电会丢失的更新。'),
      `${off?'断电后':'若此刻断电'}，RDB 恢复到 ${rdb}，丢 ${n-rdb} 次更新。AOF 重放到 ${aof}，丢 ${n-aof} 次。`];
  });
});

window.TransformerLabs.register('rd-failover', root => {
  let master=100,replica=99,down=false,promoted=false;
  lab(root,[['主库 INCR',()=>master++,()=>down||master>=106],
    ['同步一条',()=>replica++,()=>down||replica===master],
    ['主库故障',()=>{down=true;},()=>down],['晋升副本',()=>{promoted=true;},()=>!down||promoted]],()=>{
    const history=(label,count)=>row(label,seq(master-98).map(i=>cell(i+99,i+99<=count?'ok':'warn')));
    return [note('从 count = 99 开始，假设每次写已回复客户端，故障后无法补传，只有一个可晋升副本。')+
      history(down?'原主离线':'主节点',master)+history(promoted?'新主节点':'副本',replica)+
      note('绿色表示已应用，橙线表示缺失。省略 Sentinel 检测和选举。'),
      promoted?`新主 count = ${replica}，丢失 ${master-replica} 次已确认写入。`:down?'主节点不可用，尚未完成切换。':`读副本得到 ${replica}，落后 ${master-replica} 次写入。`];
  });
});

window.TransformerLabs.register('rd-slots', root => {
  // CRC16/XMODEM for the ASCII keys in this example.
  function slot(key){
    let crc=0;
    for(const c of key){
      crc^=c.charCodeAt(0)<<8;
      for(let i=0;i<8;i++) crc=((crc<<1)^((crc&32768)?0x1021:0))&65535;
    }
    return crc%16384;
  }
  let tag=false,id='run001';
  lab(root,[['使用花括号',()=>{tag=!tag;},null,()=>tag],['切换任务',()=>{id=id==='run001'?'run002':'run001';}]],()=>{
    const keys=['status','progress','lock'].map(x=>`agent:${tag?'{'+id+'}':id}:${x}`);
    const slots=keys.map(x=>slot(tag?id:x));
    return [note('横轴为槽 0 至 16383。计算 CRC16 后对 16384 取模。')+
      keys.map((k,i)=>note(k)+bar('槽号',slots[i],16383,tag?'ok':'on')).join(''),
      new Set(slots).size===1?`只计算 ${id}，三个 Key 同槽，可以一起执行多 Key 命令。`:'完整 Key 映射到不同槽，要求同槽的命令会报 CROSSSLOT。'];
  });
});
})();
