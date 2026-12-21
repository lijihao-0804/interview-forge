(() => {
  'use strict';
  const seq = (n, f) => Array.from({length:n}, (_, i) => f(i));
  const cell = (x, on=false, w=1) => `<span style="flex-grow:${w}" class="os-vm-cell${on?' os-vm-on':''}">${x}</span>`;
  const row = (...items) => '<div class="os-vm-row">'+items.join('')+'</div>';
  const line = (...items) => row(...items.map(x=>cell(x)));
  const bar = (name,x,max) => `<div>${name} · ${x}<div class="os-vm-track"><div style="width:${100*x/max}%"></div></div></div>`;
  function lab(root, fields, note, draw, actions={}) {
    root.innerHTML = `<div class="os-vm"><div class="tl-note">${note}</div>
      <div class="tl-controls">${fields.map(([label,a,b,v])=>`<label>${label} ${Array.isArray(a)
        ? '<select>'+a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')+'</select>'
        : `<b></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}
      ${Object.keys(actions).map(x=>`<button type="button">${x}</button>`).join('')}</div>
      <div class="os-vm-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const inputs = [...root.querySelectorAll('input,select')];
    function update() {
      const [view, result] = draw(...inputs.map(e=>{
        if(e.type==='range') e.previousElementSibling.textContent=e.value;
        return +e.value;
      }));
      root.querySelector('.os-vm-view').innerHTML=view;
      root.querySelector('.tl-result').innerHTML=result;
    }
    inputs.forEach(e=>e.addEventListener('input',update));
    root.querySelectorAll('button').forEach((e,i)=>e.onclick=()=>{Object.values(actions)[i](); update();});
    update();
  }

  window.TransformerLabs.register('os-address', root => {
    const hex=(x,n)=>'0x'+x.toString(16).toUpperCase().padStart(n,'0');
    lab(root,[['虚拟页',0,15,1],['页内偏移',0,4095,564],['进程',['甲','乙']]],'按字节寻址，4 KiB 页，物理地址 20 位。自设全驻留页表，甲页号加 8 得页框，乙加 32。',(v,d,p)=>{
      const f=v+(p?32:8),a=v*4096+d,b=f*4096+d;
      const bits=(x,n)=>row(...x.toString(2).padStart(n,'0').match(/.{4}/g).map((group,i)=>cell(group,i<n/4-3)));
      return ['虚拟 '+hex(a,4)+bits(a,16)+line('页号 '+v,'↓ 页表','框号 '+f)+'物理 '+hex(b,5)+bits(b,20),
        `高 4 位换成 8 位框号，低 12 位不变。${f} × 4096 ＋ ${d} ＝ ${b}。`];
    });
  });

  window.TransformerLabs.register('os-walk', root => {
    const h=x=>'0x'+x.toString(16).toUpperCase();
    lab(root,[['目录索引',0,7,1],['叶索引',0,15,3],['偏移',0,4095,42]],'32 位，10＋10＋12，表项 4 字节。根基址 0x1000，目录 i 指向第 7+i 框，叶 j 映到第 40+16(i−1)+j 框。均已驻留。',(i,j,d)=>{
      const table=(7+i)*4096,f=40+16*(i-1)+j;
      return [row(cell('目录 '+i,false,10),cell('叶 '+j,true,10),cell('偏移 '+d,false,12))+
        line('虚拟地址',h(i*2**22+j*4096+d))+line('根项 '+h(4096+i*4),'→ '+h(table))+line('叶项 '+h(table+j*4),'→ 框 '+h(f))+line('数据',h(f*4096+d)),
        `不计缓存，先读 2 个表项，再读 1 次数据。叶项地址与数据地址相差 ${f*4096+d-table-j*4} 字节。`];
    });
  });

  window.TransformerLabs.register('os-sparse', root => {
    lab(root,[['映射页数',1,16,8],['分布',['从第零页连续放','每隔 4 MiB 放一页']]],'32 位两级分页，每表 1024 项，每项 4 字节。按需分配整张表，单独计算页表空间。',(n,spread)=>{
      const branches=spread?n:1,k=4*(1+branches);
      return [line('根目录 · 4 KiB')+row(...seq(n,i=>cell(i<branches?'↓':'空',i<branches)))+
        row(...seq(branches,()=>cell((spread?1:n)+'项')))+bar('二级表总量（含根，KiB）',k,68),
        `${branches} 张叶表，共占 ${k} KiB，比完整单级表 4096 KiB 少 ${4096-k} KiB。数据另占 ${4*n} KiB。`];
    });
  });

  window.TransformerLabs.register('os-tlb', root => {
    lab(root,[['遍历',['逐行','逐列']],['缓存项',1,4,3],['访问步数',1,16,12]],'四行各占一页，每行选四个位置。全相联 TLB 初空，最近最少使用者先出。页均驻留，未命中读两级表。',(col,k,n)=>{
      const cache=[],events=[];
      let hits=0;
      for(let i=0;i<n;i++){
        const p=col?i%4:i>>2,j=cache.indexOf(p);
        if(j>=0){hits++;cache.splice(j,1);}
        cache.unshift(p);
        if(cache.length>k) cache.pop();
        events.push({p,hit:j>=0});
      }
      return ['按数组位置标访问序号，命中带 ✓'+seq(4,r=>row(...seq(4,c=>{
        const i=col?4*c+r:4*r+c;
        return cell(i<n?i+1+(events[i].hit?'✓':''):'·',i===n-1);
      }))).join('')+'缓存从新到旧'+row(...cache.map(p=>cell('页 '+p))),
      `命中 ${hits}/${n}，额外读表 ${2*(n-hits)} 次，缺页 0 次。`];
    });
  });

  window.TransformerLabs.register('os-replace', root => {
    lab(root,[['算法',['先进先出 FIFO','最近最少用 LRU','时钟 Clock','最优 OPT']],['页框',2,5,3],['步数',1,12,12]],'空框从左装入，首次也算缺页。时钟从框 0 开始，装入与命中置 1，箭头指下次扫描起点。最优法可预知未来，同远取左。',(mode,k,n)=>{
      const refs=[1,2,3,4,1,2,5,1,2,3,4,5],frames=[],bit=[],age=[],events=[];
      let hand=0,faults=0;
      for(let i=0;i<n;i++){
        const p=refs[i];
        let j=frames.indexOf(p),victim='—',cleared=[];
        const miss=j<0;
        if(miss){
          faults++;
          if(frames.length<k) j=frames.length;
          else if(mode===2){
            while(bit[hand]){
              cleared.push(hand);
              bit[hand]=0;
              hand=(hand+1)%k;
            }
            j=hand;
          }else if(mode===3){
            const future=frames.map(x=>{const t=refs.indexOf(x,i+1);return t<0?Infinity:t;});
            j=future.indexOf(Math.max(...future));
          }else j=age.indexOf(Math.min(...age));
          victim=frames[j]??'—';
          frames[j]=p;
          age[j]=i;
          hand=(j+1)%k;
        }
        if(mode===1) age[j]=i;
        bit[j]=1;
        events.push({miss,victim,cleared,slots:frames.slice()});
      }
      const last=events.at(-1);
      return ['引用串 · 缺页标 ×'+row(...refs.map((x,i)=>cell(x+'<br>'+(i<n?events[i].miss?'×':'✓':'·'),i===n-1)))+
        '当前框，从 0 编号'+row(...seq(k,j=>cell((mode===2&&j===hand?'→':'')+(frames[j]??'空')+(mode===2?'<br>位 '+(bit[j]??0):''),frames[j]===refs[n-1])))+
        '框内容历史（每列一步）'+seq(k,j=>row(...events.map(e=>cell(e.slots[j]??'·',e.miss)))).join(''),
        `缺页 ${faults}/${n}，命中 ${n-faults}。本步${last.miss?'缺页，换出 '+last.victim:'命中'}。${last.cleared.length?'依次清零框 '+last.cleared.join('、')+'。':''}`];
    });
  });

  window.TransformerLabs.register('os-holes', root => {
    lab(root,[['策略',['首次适配','最佳适配','最差适配']],['首块大小',1,10,4],['次块大小',1,12,9]],'单位 KiB。三个空洞被占用区隔开，从低址切割，同长取左。斜线表示新占用。',(mode,a,b)=>{
      const free=[6,10,4];
      function take(x){
        const choices=[0,1,2].filter(i=>free[i]>=x);
        if(mode) choices.sort((i,j)=>(free[i]-free[j])*(mode===1?1:-1));
        if(choices.length) free[choices[0]]-=x;
        return choices[0];
      }
      const map=()=>row(...[6,10,4].map((size,i)=>`<div class="os-vm-hole" style="flex:${size}"><div style="width:${100*(1-free[i]/size)}%"></div>余${free[i]}</div>`));
      let view=map();
      const first=take(a);
      view+='首次分配后'+map();
      const largest=Math.max(...free),second=take(b);
      return [view+'再次尝试后'+map(),`首块落入第 ${first+1} 孔。此时共余 ${20-a}，最大连续空间 ${largest}。${second!==undefined?'次块落入第 '+(second+1)+' 孔。':20-a>=b?'外部碎片导致失败。':'总量不足。'}`];
    });
  });
})();
