(() => {
  'use strict';

  // Bundles load independently. Keep inputs mounted and state local to this reader root.
  const row = (...cells) => '<div class="dist-row">' + cells.join('') + '</div>';
  const box = (s, active=false) => '<span class="dist-cell' + (active?' dist-on':'') + '">' + s + '</span>';
  const note = s => '<div class="tl-note">' + s + '</div>';
  const bar = (s,n,max,start=0) => '<div>' + s + '<div class="dist-track"><div style="margin-left:' +
    100*start/max + '%;width:' + 100*n/max + '%"></div></div></div>';

  function mount(root, fields, draw, actions={}) {
    root.innerHTML = '<div class="dist-replay"><div class="tl-controls">' +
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

  window.TransformerLabs.register('dist-contract', root => {
    mount(root,[['账号','甲|乙'],['意图键','原键|新键'],['座位','一号|二号']],(u,k,s)=>{
      const same=!u&&!k;
      return [note('已存甲的原键，参数为一号座位，返回订单 41。仅模拟创建接口的去重层，不检查余票。')+
        row(box('甲'),box('原键'),box('一号'))+
        row(box(u?'乙':'甲',!u),box(k?'新键':'原键',!k),box(s?'二号':'一号',!s)),
        same?s?'同键异参，拒绝请求，新增 0 单。':'命中同一意图，回放订单 41，新增 0 单。':'账号或键不同，新增 1 单。去重层不能推断两次点击是否同一意图。'];
    });
  });

  window.TransformerLabs.register('dist-race', root => {
    mount(root,[['乙查询时刻',1,5,2],['约束','仅订单主键|另加意图唯一']],(t,guard)=>{
      const clash=t<3;
      return [note('甲在 0 查空，3 提交。乙在 6 尝试提交。读已提交，同刻先提交，订单主键各自生成。条带为查询到提交。')+
        bar('甲 · 0 至 3',3,6)+bar(`乙 · ${t} 至 6`,6-t,6,t)+
        row(box('甲写入 41',true),box(!clash?'乙读到 41':guard?'乙冲突':'乙写入 42',clash&&!guard)),
        `同一意图得到 ${1+ +(clash&&!guard)} 张订单。${clash?'两次查询都看不到对方提交。唯一冲突后应取回原结果。':'本次恰好串行，不能证明并发安全。'}`];
    });
  });

  window.TransformerLabs.register('dist-inbox', root => {
    mount(root,[['写入顺序','库存先提交|去重先提交|同一事务'],['宕机位置','第一步后|两步后未确认|已确认']],(m,p)=>{
      const recorded=p>0||m===1, reduced=p>0||m===0, replay=p<2&&!recorded;
      const n=+reduced+ +replay;
      return [note('初始 5 张，每条事件扣 1 张。未确认则重投一次。同一事务在第二步后提交，第一步后崩溃会整体回滚。')+
        row(box('已扣 '+ +reduced,reduced),box(recorded?'已记事件':'无记录',recorded),box(p===2?'已确认':'未确认'))+
        bar('恢复后库存 '+(5-n),5-n,5),
        `重投另扣 ${+replay} 张，共扣 ${n} 张。${n===2?'库存已改，去重证据缺失。':!n?'去重记录挡住了尚未执行的扣减。':'本次恰好生效一次。'}`];
    });
  });

  window.TransformerLabs.register('dist-expiry', root => {
    mount(root,[['去重有效天数',1,14,7],['重放日',1,15,8],['业务唯一索引','无|保留支付单']],(d,t,g)=>{
      return [note('第 0 天成功，临时键到期立即删除，重放不续期。持久索引按支付单限制一次入账。')+
        bar(`临时键有效至第 ${d} 天前`,d,15)+bar('重放等待 '+t+' 天',t,15),
        `临时键${t>=d?'已过期':'仍有效'}，累计入账 ${1+ +(t>=d&&!g)} 次。${g?'支付单唯一约束仍在。':'有效期须大于最后一次可能重放的间隔。'}`];
    });
  });

  window.TransformerLabs.register('dist-finale', root => {
    function orders(s) {
      return s ? [...new Set(s)].flatMap(c=>orders(s.replace(c,'')).map(t=>c+t)) : [''];
    }
    const histories=orders('付付释投');
    function run(s) {
      let seat='冻',ticket=false;
      const trace=[...s].map(c=>{
        if(seat==='冻'&&c!=='投') seat=c==='付'?'定':'空';
        if(c==='投'&&seat==='定') ticket=true;
        return box(c+'<br>'+seat+'<br>'+(ticket?'票':'·'),ticket);
      });
      return {trace,out:ticket?'出票':seat==='空'?'待退':'积压'};
    }
    mount(root,[['结束补扫','开启|关闭'],['历史序号',1,12,1]],(off,i)=>{
      const results=histories.map(s=>run(s+(off?'':'投')));
      return [note('付为同一支付回调，释为超时释放，投为扫描出票。库存从冻结到确定或空闲，终态互斥。按订单去重，末列可能含补扫。')+
        '<div class="dist-orders">'+results.map(({out},j)=>box(`${j+1} ${out}`,j===i-1)).join('')+'</div>'+
        note('依次为事件、库存、是否已有票')+row(...results[i-1].trace),
        ['出票','待退','积压'].map(s=>s+' '+results.filter(r=>r.out===s).length).join('，')+'。待退仅表示已生成退款义务。'];
    });
  });
})();
