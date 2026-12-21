(() => {
  'use strict';

  const seq = (n, f) => Array.from({length:n}, (_,i) => f(i));
  const sum = a => a.reduce((x,y) => x+y,0);
  const fmt = x => +x.toFixed(2);
  const pct = x => fmt(100*x)+'%';
  const note = s => '<div class="tl-note">'+s+'</div>';
  const cell = (s,k=0) => `<span class="infra-c${k}">${s}</span>`;
  const grid = (n,a) => `<div class="infra-grid" style="grid-template-columns:repeat(${n},minmax(0,1fr))">${a.join('')}</div>`;
  const track = (label,parts,max) => `<div>${label}<div class="infra-track">${parts.map((x,i)=>`<i class="infra-c${i%3+1}" style="width:${100*x/max}%"></i>`).join('')}</div></div>`;
  const bars = (names,a,unit,max=Math.max(...a)) => a.map((x,i)=>track(names[i]+' · '+fmt(x)+' '+unit,[x],max||1)).join('');

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-parallel">
      <div class="tl-controls">${fields.map(([title,a,b,v])=>`<label>${title} ${Array.isArray(a)
        ? `<select>${a.map((x,i)=>`<option value="${i}">${x}</option>`).join('')}</select>`
        : `<b class="tl-num"></b><input type="range" min="${a}" max="${b}" value="${v}">`}</label>`).join('')}</div>
      <div class="infra-view"></div><div class="tl-result" aria-live="polite"></div></div>`;
    const controls = [...root.querySelectorAll('input,select')];
    function update() {
      const [view,result] = draw(...controls.map(el=>{
        if (el.type==='range') el.previousElementSibling.textContent = el.value;
        return Number(el.value);
      }));
      root.querySelector('.infra-view').innerHTML = view;
      root.querySelector('.tl-result').innerHTML = result;
    }
    controls.forEach(el=>el.addEventListener('input',update));
    update();
  }

  window.TransformerLabs.register('infra-zero', root => {
    mount(root, [["分片",["复制","一级","二级","三级"]],["卡数",["4","8","16"]]], (z,i)=>{
      const n=4<<i,mem=[14,14,84].map((x,j)=>x/(z>=3-j?n:1))
      return [note('70 亿参数，权重和梯度各 2 字节，主权重及矩共 12 字节。每行展示各卡持有的份额，整＝完整复制，数字为分片号。')+mem.map((x,j)=>['权重','梯度','优化器含主权重'][j]+` · 每卡 ${x} GB`+grid(Math.min(n,8),seq(n,k=>z>=3-j?cell(k,2):cell('整',1)))).join(''),
        `每卡常驻 ${sum(mem)} GB。${z===3?'计算前还要聚合当前模块的权重。':'权重仍完整复制。'}未计激活和临时缓冲，不能据此判定峰值。`]
    });
  });

  window.TransformerLabs.register('infra-tensor', root => {
    mount(root, [["末项",-4,4,2],["切分",["两卡","四卡"]]], (x,k)=>{
      const v=[1,2,-1,x],w=[[1,2],[3,0],[2,-1],[1,3]],m=2-k
      const parts=seq(4/m,j=>seq(2,h=>sum(seq(m,r=>v[j*m+r]*w[j*m+r][h]))))
      return [note('输入按特征切，权重按行切。每行同色格归同一卡，计算输入行向量乘权重矩阵。')+grid(4,['卡号','输入','权重甲','权重乙'].map(x=>cell(x)).concat(v.flatMap((t,i)=>[Math.floor(i/m),t,...w[i]].map(y=>cell(y,1+Math.floor(i/m)%2)))))+note('局部积逐项相加，再把结果发给所有卡')+parts.map(p=>`[${p.join('，')}]`).join(' ＋ '),
        `归约结果 [${sum(parts.map(p=>p[0]))}，${sum(parts.map(p=>p[1]))}]。每卡 ${2*m} 次乘法，归约向量仍为两项。`]
    });
  });

  window.TransformerLabs.register('infra-bubble', root => {
    mount(root, [["流水段",2,6,4],["微批",1,10,4]], (p,m)=>{
      const t=p+m-1
      return [note('横向为时隙，每行一段。数字为微批号，空格为气泡。只画前向，等时分段、无通信成本。')+grid(t,seq(p,i=>seq(t,j=>j<i||j>=i+m?cell(''):cell(j-i+1,1+(j-i)%3))).flat()),
        `耗时 ${t} 拍，空闲 ${p*(p-1)}/${p*t} 段拍，气泡率 ${pct((p-1)/t)}。先完成所有前向再反向、两程等时的调度也有相同比例。`]
    });
  });

  window.TransformerLabs.register('infra-expert', root => {
    mount(root, [["首专家词元",4,16,8],["每专家容量",3,8,5]], (n,c)=>{
      const loads=[n,...seq(3,i=>Math.floor((18-n-i)/3))],lost=sum(loads.map(x=>Math.max(0,x-c)))
      return [note('16 个词元各选一个专家，余量轮流分给后三位。每行一个专家，✓ 执行，○ 空位，× 超额且不改派。')+grid(16,loads.flatMap(x=>seq(16,i=>i<x?i<c?cell('✓',2):cell('×',3):i<c?cell('○'):cell('')))),
        `负载 ${loads.join(' / ')}，总容量 ${4*c}，仍有 ${lost} 个丢弃，空置 ${4*c-16+lost} 个位置。`]
    });
  });

  // 多维并行的进程坐标由连续的张量组、流水段和副本组成。
  window.TransformerLabs.register('infra-mesh', root => {
    mount(root, [['张量并行度',['2','4']],['流水段数',['2','4']],['选中进程',0,15,3]], (a,b,id)=>{
      const tp=2<<a, pp=2<<b, dp=16/(tp*pp)
      const groups=[
        seq(tp,i=>id-id%tp+i),
        seq(pp,i=>Math.floor(id/(tp*pp))*tp*pp+i*tp+id%tp),
        seq(dp,i=>i*tp*pp+id%(tp*pp))
      ]
      const view=groups.map((group,i)=>['同层张量组','同一流水线的对应分片','同步梯度的数据组'][i]+
        grid(8,seq(16,j=>cell(j,j===id?3:group.includes(j)?1:0)))).join('')
      return [note('每卡一个进程。深色为自己，强调色为同组伙伴。编号先排张量分片，再排流水段，最后排数据副本。')+view,
        `16 卡 = ${tp} 分片 × ${pp} 段 × ${dp} 副本。每副本每步处理 8 个样本，全局批量为 ${8*dp}，只有数据副本增加独立样本。`]
    });
  });

  window.TransformerLabs.register('infra-ring', root => {
    mount(root, [["完成轮数",0,6,3],["每卡原始梯度 MB",4,100,40]], (r,size)=>{
      let data=seq(4,i=>seq(4,j=>(i+1)*(j+1)))
      for(let t=0;t<r;t++){
        const next=data.map(row=>row.slice())
        for(let i=0;i<4;i++){
          const j=(i-t+8)%4,d=(i+1)%4
          next[d][j]=data[i][j]+(t<3?data[d][j]:0)
        }
        data=next
      }
      return [note('每行一卡，每列一块，数字代表块内示例值。按 0→1→2→3→0 发送，箭头标下一轮发送块，✓ 为完整和。')+grid(4,data.flatMap((row,i)=>row.map((x,j)=>{
        const send=r<6&&j===(i-r+8)%4,done=x===10*(j+1)
        return cell(x+(done?'✓':'')+(send?'→':''),send?3:done?2:0)
      }))),
        `${r<3?'归约分散进行中':r===3?'每卡已有一块完整和':r<6?'全收集进行中':'四卡均得 [10，20，30，40]'}。每轮每卡发送 ${size/4} MB，累计发送 ${size*r/4} MB，接收等量。`]
    });
  });

  window.TransformerLabs.register('infra-fabric', root => {
    mount(root, [["分组",["节点内配对","跨节点配对"]],["网卡 GB/s",10,100,25]], (cross,bw)=>{
      const ids=cross?[0,2,1,3]:[0,1,2,3]
      return [note('两行代表两个节点。同组两卡每步互发 1 GB。节点内每对独享 100 GB/s，节点间共享一条全双工链路。')+grid(2,ids.map(i=>cell(`卡 ${i} · ${i<2?'甲':'乙'}组`,1+(i>>1))))+bars(['节点内配对','跨节点配对'],[10,2000/bw],'毫秒'),
        `当前单向跨节点 ${cross?2:0} GB。忽略启动，完成交换至少需 ${fmt(cross?2000/bw:10)} 毫秒。`]
    });
  });
})();
