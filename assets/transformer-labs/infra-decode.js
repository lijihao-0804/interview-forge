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
  const plot = (a,max) => `<div class="infra-plot">${a.map(x=>`<i title="${fmt(x)}" style="height:${100*x/max}%"></i>`).join('')}</div>`;

  function mount(root, fields, draw) {
    root.innerHTML = `<div class="infra-decode">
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

  window.TransformerLabs.register('infra-phases', root => {
    mount(root, [["提示长度",["128","512","2048","8192"]],["输出词元",2,128,32]], (i,n)=>{
      const p=128*4**i,first=5+p/16,steps=seq(n-1,j=>8+(p+j+1)/512),rest=sum(steps)
      return [note('示例单请求，无排队。预填充含首词，固定 5 毫秒加每毫秒 16 词元。之后每步 8 毫秒加历史长度除以 512 毫秒。')+track(`预填充 ${first} ＋ 解码 ${fmt(rest)} 毫秒`,[first,rest],first+rest)+note('后续逐步延迟，纵轴 0–25 毫秒')+plot(steps,25),
        `首词 ${first} 毫秒，后续 ${n-1} 步平均 ${fmt(rest/(n-1))} 毫秒，总计 ${fmt(first+rest)} 毫秒。长提示也抬高每步读取成本。`]
    });
  });

  window.TransformerLabs.register('infra-kv', root => {
    mount(root, [["键值头",["32","8","1"]],["每路千词元（1024）",1,32,8],["并发",1,32,8]], (i,l,n)=>{
      const h=[32,8,1][i],one=2*32*h*128*2*l*1024/2**30,cap=Math.floor(24/one)
      return [note('32 层，头维 128，键和值各 2 字节/元素。仅缓存预算 24 GiB，等长且无共享。每格一路，× 表示超预算。')+grid(8,seq(n,j=>cell(j<cap?j+1:'×',j<cap?1:3)))+track('缓存占用（满格截断）',[Math.min(24,n*one)],24),
        `每词元 ${16*h} KiB，每路 ${one*1024} MiB，共 ${fmt(one*n)} GiB。理论最多 ${cap} 路，未计分页开销。`]
    });
  });

  window.TransformerLabs.register('infra-continuous', root => {
    mount(root, [["调度",["静态","连续"]],["首请求步数",2,9,7]], (mode,n)=>{
      const lengths=[n,2,3,1,4,2],lanes=[[],[]],end=[0,0]
      lengths.forEach((len,i)=>{
        const j=mode?Number(end[1]<end[0]):i%2
        const s=!mode&&j===0?Math.max(...end):end[j]
        if(!mode&&j===0) end[1]=s
        for(let t=s;t<s+len;t++) lanes[j][t]=i
        end[j]=s+len
      })
      const t=Math.max(...end)
      return [note(`六个请求已就绪，长度 ${lengths.join('、')}。两槽每拍各出一词，忽略预填充及切换。每行一个槽，按编号入队。`)+grid(t,lanes.flatMap(row=>seq(t,i=>row[i]==null?cell('·'):cell(row[i]+1,1+row[i]%3)))),
        `共 ${t} 拍，空置 ${2*t-sum(lengths)} 槽拍，有效吞吐 ${fmt(sum(lengths)/t)} 词元/拍。${mode?'任一槽释放即可补位。':'每对请求都结束后才开下一批。'}`]
    });
  });

  window.TransformerLabs.register('infra-pages', root => {
    mount(root, [["每页词元",["4","8","16"]],["第三路长度",1,32,9]], (i,n)=>{
      const b=4<<i,lens=[7,13,n],pages=lens.map(x=>Math.ceil(x/b)),total=sum(pages)*b
      return [note('按需分配整页，不共享前缀。每行一页，数字为序列号，点为已分配但未使用的位置。')+grid(b,lens.flatMap((x,j)=>seq(pages[j]*b,k=>k<x?cell(j+1,j+1):cell('·')))),
        `分配 ${sum(pages)} 页，尾部浪费 ${total-sum(lens)} 个位置，占 ${pct(1-sum(lens)/total)}。页表需 ${sum(pages)} 个条目。`]
    });
  });

  window.TransformerLabs.register('infra-draft', root => {
    mount(root, [["草稿词元",1,8,4],["逐词接受率（%）",0,100,80],["每词草稿毫秒",1,6,2]], (k,p,c)=>{
      const probs=seq(k+1,i=>(p/100)**i),advance=sum(probs),t=k*c+10+k
      return [note('独立同接受率。首个拒绝处补一个正确词，全过则奖励一词。各行是本轮至少输出该词数的概率。')+probs.map((x,i)=>track(`${i+1} 词 · ${pct(x)}`,[x],1)).join(''),
        `平均推进 ${fmt(advance)} 词。验证 ${10+k} 毫秒加草稿 ${k*c} 毫秒。相对逐词 10 毫秒，长期吞吐为 ${fmt(10*advance/t)} 倍，忽略序列结束。`]
    });
  });
})();
