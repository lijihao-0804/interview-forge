(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-disk-cell${on?' os-disk-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-disk-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-disk-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-disk"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-disk-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-disk-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-offset', root => {
    const pos=[0,0];
    let linked=true,msg='甲乙共享，丙独立。';
    function read(i,n){
      const s='ABCDE'.slice(pos[i],pos[i]+n);
      pos[i]+=s.length;
      msg='本次读取 '+(s||'到达末尾')+'。';
    }
    lab(root,[],'甲打开文件，乙由甲复制描述符，丙独立打开。仅一个硬链接，无用户缓冲，三者保持打开。',()=>[
      line(linked?'目录名 → 节点':'目录名已删','节点 · 链接 '+Number(linked))+
      pos.map((x,i)=>row(cell(i?'丙':'甲乙'),...seq(6,j=>cell((x===j?'↓':'')+('ABCDE'[j]||'尾'),x===j)))).join(''),
      msg+` 两个偏移为 ${pos.join('、')}。${linked?'':'现有引用仍可访问数据。'}`],
      {甲读两字节:()=>read(0,2),乙读一字节:()=>read(0,1),丙读一字节:()=>read(1,1),删除名字:()=>{linked=false;msg='目录项解除。';}});
  });

  window.TransformerLabs.register('os-blocks', root => {
    lab(root,[['字节起点',0,20479,4095],['请求字节',1,12288,4098]],'20 KiB 稀疏文件，块长 4096 字节。冷缓存，无预读，不计元数据。完整数据块各取一次，空洞直接补零。',(s,n)=>{
      const map=[8,9,null,31,32],end=Math.min(s+n,20480);
      let reads=0,holes=0;
      const blocks=map.map((p,i)=>{
        const start=i*4096,lo=Math.max(s,start),len=Math.max(0,Math.min(end,start+4096)-lo);
        if(len&&p!==null) reads++;
        if(p===null) holes+=len;
        return `<div>${i}<div class="os-disk-block"><i style="left:${len?100*(lo-start)/4096:0}%;width:${len*100/4096}%"></i></div>${p??'洞'}<br>${len}</div>`;
      });
      return ['逻辑块号 ↓ 盘块号 ↓ 本次字节'+`<div class="os-disk-map">${blocks.join('')}</div>`,
        `首块 ${Math.floor(s/4096)}，块内偏移 ${s%4096}。返回 ${end-s} 字节，其中补零 ${holes}，读盘 ${reads} 块。`];
    });
  });

  window.TransformerLabs.register('os-seek', root => {
    lab(root,[['初始柱面',0,199,53],['策略',['按到达顺序','最短寻道优先','向上 LOOK']]],'机械盘柱面 0 至 199。请求同时就绪，最近同距按原序；LOOK 到最后一个请求折返。只算距离，不含旋转和传输。',(start,m)=>{
      const requests=[98,183,37,122,14,124,65,67],q=requests.slice(),path=[start];
      let dist=0;
      if(m===2) q.sort((a,b)=>a>=start&&b>=start?a-b:a<start&&b<start?b-a:a>=start?-1:1);
      while(q.length){
        const x=path.at(-1),d=q.map(v=>Math.abs(x-v)),j=m===1?d.indexOf(Math.min(...d)):0;
        dist+=d[j];path.push(q.splice(j,1)[0]);
      }
      const points=path.map((x,i)=>(x+4)+','+(i*15+5)).join(' ');
      return ['到达顺序 '+requests.join('、')+`<svg viewBox="0 0 208 130" role="img" aria-label="横轴为柱面，纵向向下为服务次序"><polyline points="${points}" fill="none" stroke="var(--brand)" stroke-width="1.6"/>${path.map((x,i)=>`<circle cx="${x+4}" cy="${5+i*15}" r="3" fill="currentColor"/>`).join('')}</svg>`+
        path.join(' → '),`累计移动 ${dist} 个柱面，平均每次 ${(dist/8).toFixed(2)}。横向越远，寻道距离越长。`];
    });
  });

  window.TransformerLabs.register('os-copy', root => {
    lab(root,[['文件大小（KiB）',1,64,16],['路径',['读后写','发送文件 sendfile']],['页缓存',['冷','热']]],'理想化明文发送，网卡支持分散聚集，发送文件路径引用缓存页。只计有效载荷，不计头部、重传和内部额外复制。',(n,d,hot)=>{
      const cpu=d?0:n*2,dma=n*(2-hot);
      return [(hot?line('缓存已热'):line('磁盘','设备搬运 ↓','页缓存'))+
        (d?row(cell('页缓存'),cell('引用 →',true),cell('发送队列')):line('页缓存','复制 → 用户区','复制 → 发送队列'))+
        line('发送队列','设备搬运 →','网卡')+bar('处理器复制（KiB）',cpu,n*2)+bar('设备传输（KiB）',dma,n*2),
        `处理器复制 ${d?0:2} 次，设备仍搬运 ${dma} KiB。${d?'是否能省复制取决于具体路径。':'两次复制分别跨入和跨出用户区。'}`];
    });
  });
})();
