(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-path"><div class="tl-controls">' +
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

  window.TransformerLabs.register('dist-blind', root => {
    mount(root,[['首轮故障','响应丢失|请求丢失|请求迟到'],['超时重试','新开支付单|沿用原单|暂缓重试']],(fault,mode)=>{
      const first = fault!==1, count = mode===2 ? +first : 1 + +(first && !mode);
      const item = (s,on) => box(s+'<br>'+(on?'−80 元':'无扣款'),on);
      return [row(box('手机<br>发起'),box(fault===1?'请求 ×':fault===2?'排队中':'回执 ×'),box('手机<br>超时'))+
        note('支付方按单号原子去重。下图按实际到达顺序结算，迟到请求最后到达。')+
        row(...(fault===2 ? [item('首发',mode!==1),item('重试',mode!==2)].reverse() :
          [item('首发',first),item('重试',mode===0 || (mode===1&&!first))])),
        `同一意图最终扣款 ${count*80} 元。${count===2?'新单绕过原单的去重记录。':'超时本身无法证明是否扣款，应按原单查证。'}`];
    });
  });

  window.TransformerLabs.register('dist-capacity', root => {
    mount(root,[['应用实例',1,10,3],['热点请求占比（%）',1,100,25]],(n,p)=>{
      const limits=[n*200,1200,Math.floor(100*100/p)], names=['应用层','数据库','热点行'];
      const cap=Math.min(...limits);
      return [note('每台每秒处理 200 次，库总计 1200 次，热点行串行占用 10 毫秒。固定流量比例，忽略排队开销。')+
        limits.map((v,i)=>bar(`${names[i]}允许总流量 ${v} 次/秒`,v,Math.max(...limits))).join(''),
        `理想上限 ${cap} 次/秒，受${names.filter((_,i)=>limits[i]===cap).join('和')}限制。热点预算为每秒 100 次除以热点占比。`];
    });
  });

  window.TransformerLabs.register('dist-clock', root => {
    mount(root,[['乙机钟差（毫秒）',-60,60,-35],['网络耗时（毫秒）',1,50,20],['乙机原逻辑值',0,9,2]],(d,t,l)=>{
      const r=Math.max(4,l)+1;
      return [note('甲发包时刻为 60 毫秒，逻辑值为 4。条端表示日志时间。')+
        bar('甲发出 · 60',60,170)+bar(`乙收到 · ${60+t+d}`,60+t+d,170)+
        row(box('甲 4'),box('携带 4 →'),box('乙 '+r,true)),
        `日志相差 ${t+d} 毫秒，真实耗时 ${t} 毫秒。乙取本地与消息逻辑值的较大者再加一，得到 ${r}。逻辑值大小不能反推因果。`];
    });
  });

  window.TransformerLabs.register('dist-retry', root => {
    mount(root,[['网关重试',0,3,2],['订单重试',0,3,2],['支付客户端重试',0,3,2]],(a,b,c)=>{
      const total=(a+1)*(b+1)*(c+1);
      return [note('每层都耗尽重试，外层等待内层结束，无总截止时间。每个方块代表一次调用。')+
        [a+1,(a+1)*(b+1),total].map((v,i)=>['网关','订单','支付'][i]+' × '+v+
          '<div class="dist-fan">'+ '<i></i>'.repeat(v)+'</div>').join(''),
        `每次结算放大 ${total} 倍。稳定输入每秒 50 单，长期平均每秒 ${total*50} 次下游调用。只保留支付层重试则为 ${50*(c+1)} 次。`];
    });
  });
})();
