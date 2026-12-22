(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const list = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-commit"><div class="tl-controls">' +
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

  window.TransformerLabs.register('dist-decision', root => {
    mount(root,[['断电时刻','两票已收|提交已落盘|已通知甲|已通知双方'],['恢复','尚未恢复|读取日志并重发']],(p,r)=>{
      const end=p?'提交':'中止', done=[p>=2||r,p>=3||r];
      return [note('两分支已持久准备。唯一协调者，日志可靠，未写提交决定就恢复中止。等待者不自行超时退出。')+
        row(box('甲'),box('协调者'),box('乙'))+
        row(box('赞成 →'),box('收齐'),box('← 赞成'))+
        row(box(p>=2?'← 提交':'等待',p>=2),box(p?'记提交':'未决定',p),box(p>=3?'提交 →':'等待',p>=3))+
        '<div class="dist-break">断电</div>'+
        row(box(done[0]?end:'持锁',done[0]),box(r?'恢复重发':'离线'),box(done[1]?end:'持锁',done[1])),
        `仍持锁 ${done.filter(v=>!v).length} 个。${p?'提交决定已持久化，只能补发提交。':'两张赞成票不能证明已经决定提交。'}`];
    });
  });

  window.TransformerLabs.register('dist-visibility', root => {
    mount(root,[['查甲时刻',0,10,5],['查乙时刻',0,10,5]],(a,b)=>{
      const left=a>=3?70:100,right=b>=7?130:100;
      const timeline=(label,start,at)=>label+
        `<div class="dist-track"><div style="margin-left:${10*start}%"></div><i style="left:${10*at}%"></i></div>`;
      return [note('甲向乙转 30 元，已决定提交。各自按本地已提交版本读取，无全局快照，假定不阻塞。深条从本地提交开始，竖线标出查询时刻。')+
        timeline(`甲在 3 扣款，时刻 ${a} 查得 ${left}`,3,a)+timeline(`乙在 7 入账，时刻 ${b} 查得 ${right}`,7,b)+
        row(box('甲 '+left,a>=3),box('＋'),box('乙 '+right,b>=7)),
        `合计 ${left+right} 元，偏差 ${left+right-200} 元。${left+right===200?'本次读到同一阶段。':'拼接了两个阶段的余额。'}最终总额仍为 200 元。`];
    });
  });

  window.TransformerLabs.register('dist-precommit', root => {
    mount(root,[['收到预提交','仅甲|都没有|甲乙都收到'],['参与者之间','持续分区|可互通'],['超时后','独立推进|保守等待']],(p,link,wait)=>{
      const pre=[p!==1,p===2];
      const states=pre.map(v=>link?(pre.some(Boolean)?'提交':'中止'):wait?'等待':v?'提交':'中止');
      return [note('两方已赞成，协调者发送预提交后失联，无最终消息。简化终止规则，互通时新协调者收齐两方状态，有预提交则带齐后提交。')+
        row(box('甲 · 赞成'),box('乙 · 赞成'))+
        row(...pre.map(v=>box(v?'↓ 预提交':'× 未送达',v)))+
        '<div class="dist-break">'+(link?'交换状态':'隔离到超时')+'</div>'+
        row(...states.map(v=>box(v,v==='提交'))),
        `提交 ${states.filter(v=>v==='提交').length} 方。${states[0]!==states[1]?'独立超时导致分裂，分区破坏了有界通信假设。':!link&&wait?'保留不确定性，两个分支都阻塞。':'本次结果一致。独立推进只是超时反例模型，不能保证任意分区安全。'}`];
    });
  });

  window.TransformerLabs.register('dist-unanimous', root => {
    mount(root,[['分支赞成数',0,3,2],['协调副本在线数',0,5,4]],(a,b)=>{
      return [note('三分支全部回票，五个协调副本中在线者互通且可选主。没有旧决议，决定需多数持久化后下发。')+
        row(...list(3,i=>box(i<a?'同意':'否决',i<a)))+
        row(box('拟'+(a===3?'提交':'中止')+' ↓',a===3))+
        row(...list(5,i=>box(i<b?'在线':'离线',i<b))),
        `业务还差 ${3-a} 张赞成票，日志还差 ${Math.max(0,3-b)} 份可用副本。${b<3?'无法发布新决定。':a<3?'可记录中止，不能提交。':'可记录提交。'}`];
    });
  });
})();
