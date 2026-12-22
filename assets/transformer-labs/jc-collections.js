(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i)).join('');
  const box = (label, active=false) => `<span class="jc-cell${active?' jc-on':''}">${label}</span>`;
  const lane = (label, content) => `<div class="jc-line"><b>${label}</b><div>${content || '—'}</div></div>`;
  const chain = (...items) => items.map(v => box(v)).join(' → ');
  const slots = (n, used, f=i=>i+1) => seq(n, i=>box(i<used?f(i):'·',i<used));
  const bar = (name, value, max, offset=0) => lane(name, `<div class="jc-track"><div style="margin-left:${100*offset/max}%;width:${100*value/max}%"></div></div><strong>${value}</strong>`);

  // 保留控件焦点。选择项传序号，动作按钮只改变本次挂载的局部状态。
  function lab(root, fields, draw, actions={}) {
    root.innerHTML = `<div class="jc-collections"><div class="tl-controls">${fields.map(([name,a,b,v]) =>
      `<label>${name} ${Array.isArray(a)
        ? '<select>'+a.map((t,i)=>'<option value="'+i+'">'+t+'</option>').join('')+'</select>'
        : '<b></b><input type="range" min="'+a+'" max="'+b+'" value="'+v+'">'}</label>`
    ).join('')}${Object.keys(actions).map(t=>'<button type="button">'+t+'</button>').join('')}</div>
    <div class="jc-view"></div><div class="tl-result" aria-live="polite"></div><div class="tl-note"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    const buttons = [...root.querySelectorAll('button')];
    function update() {
      const [graph, result, note, disabled=[]] = draw(...inputs.map(el=>{
        if(el.type==='range') el.previousElementSibling.textContent=el.value;
        return Number(el.value);
      }));
      root.querySelector('.jc-view').innerHTML=graph;
      root.querySelector('.tl-result').textContent=result;
      root.querySelector('.tl-note').textContent=note;
      buttons.forEach((el,i)=>el.disabled=disabled[i]||false);
    }
    inputs.forEach(el=>el.addEventListener('input',update));
    buttons.forEach((el,i)=>el.addEventListener('click',()=>{ Object.values(actions)[i](); update(); }));
    update();
  }

  window.TransformerLabs.register('jc-bins', root => {
    lab(root,[['甲的散列码',0,31,3],['乙的散列码',0,31,7],['原容量',['4','8']]],(a,b,s)=>{
      const n=4<<s
      const table=k=>lane(k+' 桶',`<div class="jc-bins">${seq(k,i=>box(`${i} · ${(a%k===i?'甲':'')+(b%k===i?'乙':'')||'空'}`,a%k===i||b%k===i))}</div>`)
      return [table(n)+lane('新增索引位',box('甲 '+Number(!!(a&n)))+box('乙 '+Number(!!(b&n))))+table(2*n),
        `两键占用 ${a%n===b%n?1:2} → ${a%(2*n)===b%(2*n)?1:2} 个桶。${a%n!==b%n?'原本就分离。':(a^b)&n?'新增位不同，迁移后分离。':'仍同桶，更新可能竞争同一桶锁。'}`,
        '不同键，使用扰动后的低位，桶号为散列值与容量减一按位与。仅画翻倍前后，容量缩小示意。']
    })
  });

  window.TransformerLabs.register('jc-copy', root => {
    lab(root,[['每批新增',1,4,2],['批数',2,5,3],['快照时点',['追加前','第一批后','全部完成后']]],(k,n,p)=>{
      const t=[0,1,n][p],size=2+k*n,old=2+k*t
      return [lane('快照指向',box('版本 '+t,true)+slots(old,old))+lane('当前数组',box('版本 '+n)+slots(size,size))+
        seq(n,i=>bar(`第 ${i+1} 批复制`,2+k*i,size)),
        `迭代漏看后续 ${size-old} 项。共复制旧引用 ${2*n+k*n*(n-1)/2} 次，仍被引用的数组共 ${size+(t<n?old:0)} 个槽。`,
        '初始两项，每批一次批量追加。只有一个迭代器，忽略临时数组和对象本身。']
    })
  });

  window.TransformerLabs.register('jc-ring', root => {
    let h=0,n=0,id=0,a=Array(4).fill('空'),msg='队列为空'
    lab(root,[],()=>[
      lane('物理槽位',`<div class="jc-bins">${seq(4,i=>box(`${i}号<br>${a[i]}<br>${i===h?'取':''}${i===(h+n)%4?'放':''}`,a[i]!=='空'))}</div>`)+lane('逻辑队列',chain(...Array.from({length:n},(_,i)=>a[(h+i)%4]))),
      `${msg}。占用 ${n}/4，剩余 ${4-n}。${n%4===0?'首尾重合，需要计数区分空满。':''}`,
      '模拟数组阻塞队列的非阻塞放入与取出。若改用阻塞调用，满时生产者等空间，空时消费者等数据。'
    ],{'尝试放入':()=>{if(n===4){msg='满，放入失败';return}a[(h+n)%4]=++id;n++;msg='放入 '+id},'尝试取出':()=>{if(!n){msg='空，未取到';return}msg='取出 '+a[h];a[h]='空';h=(h+1)%4;n--}})
  });
})();
