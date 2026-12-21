(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const list = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-id"><div class="tl-controls">' +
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

  window.TransformerLabs.register('dist-segment', root => {
    mount(root,[['每段号码数',5,30,10],['末段已用比例（%）',0,100,40]],(n,p)=>{
      const used=Math.floor(n*p/100);
      return [note('单机刚领到从 1 开始的首段。中心先持久化上界，宕机后不回收余号。深色已用，比例向下取整。')+
        '<div class="dist-slots">'+list(n,i=>box(i+1,i<used)).join('')+'</div>'+
        row(box('重启 ↓'),box(`${n+1} 至 ${2*n}`,true)),
        `已发 ${used} 个，跳过 ${n-used} 个。正常发一万个号需领 ${Math.ceil(10000/n)} 段。段越大，中心调用越少。`];
    });
  });

  window.TransformerLabs.register('dist-snow', root => {
    mount(root,[['下次毫秒',98,102,99],['毫秒 100 的末序号',4093,4095,4095],['策略','检查边界|直接回绕']],(t,last,unsafe)=>{
      const back=t<100, full=t===100&&last===4095, seq=t===100?(last+1)%4096:0;
      const stop=!unsafe&&(back||full);
      const id=t*2**22+7*4096+seq;
      return [note('固定节点 7，时间为相对毫秒。98 至 100 每毫秒都已发过序号 0。时间左移 22 位，节点左移 12 位。')+
        row(...[98,99,100,101,102].map(x=>box(x+'<br>'+(x===t?'↑':x<=100?'旧':'·'),x===t)))+
        note('毫秒 100 的最后三个序号，深色表示已用')+
        row(...[4093,4094,4095].map(n=>box(n,n<=last)))+
        row(box('时间 '+t),box('节点 7'),box(stop?'暂停':'序号 '+seq,!stop)),
        stop?(back?`回拨 ${100-t} 毫秒，拒绝发号。`:'4096 个位置已满，等到 101 毫秒。'):`编号 ${id}，${back||full?'与旧序号 0 碰撞。':'本次未重复。'}`];
    });
  });

  window.TransformerLabs.register('dist-precision', root => {
    mount(root,[['起点相对 2⁵³ 的偏移',-4,8,0]],d=>{
      const a=2n**53n+BigInt(d), b=a+1n;
      const show=x=>row(box(String(x)),box(String(BigInt(Number(x))),BigInt(Number(x))!==x));
      return [note('左为整数原文，右为双精度数转回整数。高亮表示数值改变。')+show(a)+show(b),
        `两个原始编号变成 ${new Set([Number(a),Number(b)]).size} 个浮点值。到达 2⁵³ 后这里相邻可表示值间隔为 2。跨端用十进制字符串可保留全部位。`];
    });
  });

  window.TransformerLabs.register('dist-bits', root => {
    mount(root,[['节点位数',8,14,10],['序号位数',8,14,12]],(n,s)=>{
      const t=63-n-s;
      return [note('最高符号位固定为零。下图按位宽绘制，每格一位，时间单位为毫秒。')+
        `<div class="dist-bits" style="grid-template-columns:${t}fr ${n}fr ${s}fr"><span>${t}</span><span>${n}</span><span>${s}</span></div>`+
        row(box('时间<br>'+t+' 位'),box('节点<br>'+2**n,n>=11),box('每毫秒<br>'+2**s,s>=11)),
        `时间跨度约 ${(2**t/31557600000).toFixed(1)} 年。${n>=11&&s>=11?'两项目标都满足。':'节点与序号各至少要 11 位。'}编码容量不代表实际吞吐。`];
    });
  });
})();
