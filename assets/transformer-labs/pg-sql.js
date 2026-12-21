(() => {
  'use strict';

  const list = (n, fn) => Array.from({ length: n }, (_, i) => fn(i));
  const note = text => `<div class="tl-note">${text}</div>`;
  const cell = (text, state = '') => `<span class="pg-sql-${state || 'base'}">${text}</span>`;
  const row = (...items) => `<div class="pg-sql-row">${items.join('')}</div>`;
  const bar = (label, n, max, state = 'on') =>
    `<div class="pg-sql-bar"><span>${label}</span><span><i class="pg-sql-${state || 'base'}" style="width:${100*n/max}%"></i></span><b class="tl-num">${n}</b></div>`;

  // Numeric ranges or an array of choices. Keep controls mounted while redrawing.
  function mount(root, fields, draw) {
    root.innerHTML = `<div class="pg-sql">
      <div class="tl-controls">${fields.map(([label, a, b, value]) =>
        `<label>${label} ${Array.isArray(a)
          ? `<select>${a.map((v,i) => `<option value="${i}">${v}</option>`).join('')}</select>`
          : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${value}">`}</label>`
      ).join('')}</div>
      <div class="pg-sql-view"></div><div class="tl-result" aria-live="polite"></div>
    </div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...controls.map(el => {
        if (el.type === 'range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.pg-sql-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el => el.addEventListener('input', update));
    update();
  }

  window.TransformerLabs.register('pg-mean', root => {
    mount(root, [['A 的第三次评分',0,100,80]], score => {
      const groups = [['A',[90,70,score]],['B',[86,74]],['C',[75]]]
        .map(([id,s]) => ({id,s,avg:s.reduce((a,b)=>a+b)/s.length}))
        .sort((a,b)=>b.avg-a.avg);
      return [note('每行一组，条长表示 AVG(score)，按均分降序。') +
        groups.map(({id,s,avg})=>bar(`${id} · ${s.join(' / ')}`,Number(avg.toFixed(2)),100,id==='A'?'ok':'on')).join(''),
        `A 的 COUNT(*) = 3，均分为 (160 + ${score}) ÷ 3。均分相同时 SQL 未指定先后。`];
    });
  });

  window.TransformerLabs.register('pg-rows', root => {
    mount(root,[['状态',['全部','成功','失败']],['OFFSET',0,5,1],['LIMIT',1,4,2]],(filter,offset,size)=>{
      const ids = [6,5,4,3,2,1], match = ids.filter(i=>!filter || (i%3?1:2)===filter);
      const page = match.slice(offset,offset+size);
      return [note('按时间倒序，同一小时内按 id 倒序。虚线表示跳过，绿色表示返回。') +
        ids.map(i=>row(cell(`${Math.ceil(i/2)+8} 时`),cell(`#${i}`),cell(i%3?'成功':'失败'),
          page.includes(i)?cell('返回','ok'):match.includes(i)?match.indexOf(i)<offset?cell('跳过','bad'):cell('候选','on'):cell('排除'))).join(''),
        `WHERE 留下 ${match.length} 行，跳过 ${Math.min(offset,match.length)} 行，返回 ${page.length} 行。`];
    });
  });

  window.TransformerLabs.register('pg-groups', root => {
    mount(root,[['统计口径',['FILTER 计成功','WHERE 只留成功']],['HAVING COUNT(*) ≥',1,4,2]],onlyDraw);
    function onlyDraw(only,min) {
      let count=0;
      const view = ['✓✓×','✓×','×'].map((s,i)=>{
        const wins=s.split('✓').length-1, n=only?wins:s.length, keep=n>=min;
        if(keep) count++;
        return row(cell(`A${i+1}`),...[...s.padEnd(3,'·')].map(x=>cell(x==='×'&&only?'删':x,x==='✓'?'ok':x==='×'&&!only?'on':'')),
          cell(keep?`${wins}/${n}`:'淘汰',keep?'ok':'bad'));
      }).join('');
      return [note('✓ 成功，× 失败，· 无记录。末列为成功数 / 组内行数。')+view,
        `输出 ${count} 组。${only?'失败行在分组前已删除，全失败的组消失。':'FILTER 只限制成功计数，失败行仍计入 COUNT(*)。'}`];
    }
  });

  window.TransformerLabs.register('pg-join', root => {
    mount(root,[['连接',['LEFT JOIN','INNER JOIN']],['成功条件',['ON','WHERE','不限制']],['A 成功次数',0,3,2]],(inner,pos,n)=>{
      let total=0;
      const view=[list(n,i=>`✓${i+1}`),['×1'],[]].map((runs,i)=>{
        const matched=runs.filter(r=>pos!==0||r.startsWith('✓'));
        const joined=matched.length||inner?matched:['NULL'];
        const out=joined.filter(r=>pos!==1||r.startsWith('✓'));
        total+=out.length;
        const stack=a=>a.join('<br>')||'—';
        return row(cell('ABC'[i]),cell(stack(runs)),cell(stack(joined),'on'),cell(stack(out),out.length?'ok':'bad'));
      }).join('');
      return [note('✓ 成功，× 失败，— 无行。每个编号代表一次运行。')+
        row(...['Agent','运行','连接后','输出'].map(x=>cell(x)))+view,
        `共 ${total} 行。${inner?'内连接只输出匹配对。':pos===1?'WHERE 会剔除失败行，也会剔除补 NULL 的行。':'左连接为每个没有匹配的 Agent 补一行 NULL。'}`];
    });
  });

  window.TransformerLabs.register('pg-rank', root => {
    mount(root,[['函数',['RANK','DENSE_RANK','ROW_NUMBER']],['C 得分',75,100,90],['K',1,4,2]],(mode,c,k)=>{
      const scores=[95,90,c,80].map((s,i)=>({s,id:'ABCD'[i]})).sort((a,b)=>b.s-a.s);
      let count=0;
      const plot=scores.map(({s,id},i)=>{
        const rank=[scores.findIndex(x=>x.s===s)+1,new Set(scores.slice(0,i+1).map(x=>x.s)).size,i+1][mode];
        if(rank<=k) count++;
        return bar(`${id} · 第${rank}名`,s,100,rank<=k?'ok':'on');
      }).join('');
      return [note('条长为得分，绿色入选。ROW_NUMBER 同分时按字母排序。')+plot,
        `名次 ≤ ${k} 共 ${count} 行。${['同分共用首个位置，下一名跳号。','每种得分占一个名次。','每行独占一个序号。'][mode]}`];
    });
  });

  window.TransformerLabs.register('pg-frame', root => {
    mount(root,[['当前行',1,4,4],['起点',['2 PRECEDING','UNBOUNDED PRECEDING','1 PRECEDING']]],(i,m)=>{
      const a=[100,200,150,300], start=Math.max(0,i-[3,4,2][m]), frame=a.slice(start,i), sum=frame.reduce((x,y)=>x+y);
      return [note('同一 Agent 的 Token，按时间和 id 升序。绿色是当前行，靛蓝为纳入的前行。')+
        row(...a.map((n,j)=>cell(`#${j+1}<br>${n}`,j===i-1?'ok':j>=start&&j<i?'on':'')))+
        bar('窗口总量',sum,750,'ok'),`${frame.join(' + ')} = ${sum}，AVG = ${(sum/frame.length).toFixed(2)}。分区开头只除以实际行数 ${frame.length}。`];
    });
  });
})();
