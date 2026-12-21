(() => {
  'use strict';

  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-model-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-model-row">${items.join('')}</div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-model">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-model-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-model-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-check', root => {
    mount(root,[['输入',['数值','NULL']],['分数 × 10',-2,12,10],['列定义',['允许空','NOT NULL']]],(empty,t,required)=>{
      const value = !empty;
      const s=t/10, valid=s>=0&&s<=1, pass=(!value||valid)&&(value||!required);
      return [note('CHECK (score >= 0 AND score <= 1)，靛蓝标出输入所在区间，第二行依次为值、CHECK、空值规则。')+
        row(...['＜0','0','(0, 1)','1','＞1'].map((x,j)=>cell(x,value&&j===(t<0?0:t===0?1:t<10?2:t===10?3:4)?'on':j===0||j===4?'bad':'')))+
        row(cell(value?s:'NULL','on'),cell(!value?'UNKNOWN':valid?'TRUE':'FALSE',!value||valid?'ok':'bad'),cell(required?'必填':'可空',required&&!value?'bad':'ok')),
        `${pass?'写入成功':'拒绝写入'}。${value?'CHECK 只拒绝 FALSE。':'UNKNOWN 通过 CHECK，只有 NOT NULL 会拦截这个空值。'}`];
    });
  });

  window.TransformerLabs.register('pg-foreign', root => {
    mount(root,[['运行租户',['B','A']],['agent_id',['001','002','003']],['引用列',['租户 + ID','仅 ID']]],(t,k,single)=>{
      const tenant='BA'[t], id=`00${k+1}`, found=k<2, same=tenant==='AB'[k], pass=found&&(single||same);
      return [note('假设 Agent ID 全局唯一，且联合键也有唯一约束。靛蓝为参与查找的列。')+
        row(cell('Run'),cell(tenant,single?'':'on'),cell(id,'on'))+
        ['A','B'].map((x,i)=>row(cell('Agent'),cell(x,single?'':x===tenant?'ok':'bad'),cell(`00${i+1}`,k===i?'ok':''))).join(''),
        !found?'拒绝，父表没有该 ID。':!pass?'拒绝，ID 存在但联合键不匹配。':!same?'仅校验 ID 会放行跨租户引用。':'允许，父记录属于同一租户。'];
    });
  });

  window.TransformerLabs.register('pg-version', root => {
    mount(root,[['B 读取',['A 提交前','A 提交后']],['更新条件',['校验 version','仅凭 id']]],(late,blind)=>{
      const pass=blind||late;
      return [note('两次更新都尝试替换名称并将 version 加一，按提交顺序向下读。')+
        row(cell('请求 A'),cell('数据库'),cell('请求 B'))+
        row(cell('读 v3','on'),cell('v3'),cell(late?'—':'读 v3',late?'':'on'))+
        row(cell('写甲','ok'),cell('甲 · v4','ok'),cell(late?'读 v4':'等待',late?'on':''))+
        row(cell('完成'),cell(pass?'乙 · v5':'甲 · v4','on'),cell(pass?'写乙':'冲突',pass?'ok':'bad')),
        `B 更新 ${pass?1:0} 行。${!pass?'预期版本 3 与 4 不符，需要重读再决定。':late?'B 读到了 A 的新值。':'旧请求覆盖了 A 的修改。'}`];
    });
  });
})();
