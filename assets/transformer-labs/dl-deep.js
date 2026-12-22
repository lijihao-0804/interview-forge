(() => {
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const sum=a=>a.reduce((s,x)=>s+x,0)
  const fmt = x => x !== 0 && Math.abs(x) < 0.0005 ? x.toExponential(1) : String(+x.toFixed(3))
  const result=s=>`<div class="tl-result">${s}</div>`
  const note=s=>`<div class="tl-note">${s}</div>`

  // A list of choices creates a select. Numeric specs use min, max, step, default.
  function mount(root, specs, draw) {
    root.innerHTML='<div class="tl-controls dl-deep-tools"></div><div class="dl-deep-view" aria-live="polite"></div>'
    const [tools, view] = root.children
    const inputs = specs.map(([label, min, max, step, value]) => {
      const tag = document.createElement('label')
      tag.innerHTML=Array.isArray(min)?label+'<select>'+min.map((s,i)=>`<option value="${i}">${s}</option>`).join('')+'</select>':
        `${label} <span class="tl-num"></span><input type="range" min="${min}" max="${max}" step="${step}" value="${value}">`
      tools.append(tag)
      const input=tag.lastElementChild
      input.setAttribute('aria-label',label)
      input.addEventListener('input',update)
      return input
    })
    function update() {
      view.innerHTML=draw(...inputs.map(el=>{
        if(el.previousElementSibling)el.previousElementSibling.textContent=el.value
        return +el.value
      }))
    }
    update()
  }

  // Keep zero centered for signed values. Probabilities start at the left edge.
  function bars(rows,limit=0,zero=50){
    const m = Math.max(limit, ...rows.map(r => Math.abs(r[1]))) || 1
    return rows.map(([name,x,color])=>{
      const w=x/m*(100-zero)
      return `<div class="dl-deep-row"><span>${name}</span><div style="--zero:${zero}%"><i style="left:${zero+Math.min(w,0)}%;width:${Math.abs(w)}%;background:var(--${color||(x<0?'warning':'brand')})"></i></div><span class="tl-num">${fmt(x)}</span></div>`
    }).join('')
  }
  const svg=(body,h=170)=>`<svg aria-hidden="true" viewBox="0 0 260 ${h}">${body}</svg>`
  const path=(pts,c='brand',w=2)=>`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--${c})" stroke-width="${w}"/>`
  const dot=(x,y,c='success',r=4)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--${c})"/>`
  const label=(x,y,t)=>`<text x="${x}" y="${y}" text-anchor="middle" fill="var(--text)" font-size="13">${t}</text>`
  function grid(title,a,n,focus=()=>false,scale=Math.max(...a.map(Math.abs))||1){
    return `<div class="dl-deep-map">${title}<div style="grid-template-columns:repeat(${n},1fr)">${a.map((x,i)=>`<span style="--tone:var(--${x<0?'warning':'brand'});--v:${(typeof x==="number"?Math.abs(x):0)/scale*34}%;${focus(i)?'outline:2px solid var(--success);outline-offset:-2px':''}">${typeof x==='number'?fmt(x):x}</span>`).join('')}</div></div>`
  }
  const maps=(...items)=>'<div class="dl-deep-maps">'+items.join('')+'</div>'

  window.TransformerLabs.register('dl-depth', root => {
    mount(root,[['每层导数',.1,1.6,.1,.5],['回传层数',1,20,1,9]],(r,n)=>{
      // Keep the log axis stable across changes to depth and derivative.
      const x=i=>47+10*i, y=i=>75-11*i*Math.log10(r)
      const ticks=[4,2,0,-2,-4,-6].map(e=>{
        const row=75-11*e
        return path([[47,row],[247,row]],e===0?'muted':'line',1)+label(22,row+4,e===0?'1':'1e'+e)
      }).join('')
      const points=seq(n+1,i=>[x(i),Math.min(145,y(i))])
      return svg(ticks+path(points)+points.map(([u,v])=>dot(u,v,v===145?'warning':'brand',3)).join('')+
        label(47,163,0)+label(147,163,'回传层数')+label(244,163,20))+
        result(`初始梯度 1 × ${r}^${n} ≈ ${Number((r**n).toPrecision(4))}`)+
        note('纵轴为对数尺度，1e−2 表示 0.01。橙点表示梯度已低于图示范围。每层导数小于 1 时，越靠近输入端，梯度越小。')
    })
  })

  window.TransformerLabs.register('dl-norm', root => {
    mount(root,[['统计方式',['BatchNorm','LayerNorm']],['样本 1 的特征 2',0,100,5,10],['观察行',1,4,1,1],['观察列',1,3,1,2]],(k,t,r,c)=>{
      const a=seq(12,i=>(1+Math.floor(i/3))*10**(i%3));a[1]=t
      const same=(i,j)=>k?Math.floor(i/3)===Math.floor(j/3):i%3===j%3
      const idx=3*(r-1)+c-1,focus=i=>same(i,idx)
      const stats=i=>{
        const group=a.filter((_,j)=>same(i,j)),m=sum(group)/group.length
        return [m,sum(group.map(x=>(x-m)**2))/group.length]
      }
      const b=a.map((x,i)=>{const [m,v]=stats(i);return (x-m)/Math.sqrt(v+1e-5)})
      const [m,v]=stats(idx)
      return maps(grid('输入',a,3,focus),grid('归一化',b,3,focus,2))+result(`框内均值 ${fmt(m)}，方差 ${fmt(v)}。第 ${r} 行第 ${c} 列 → ${fmt(b[idx])}`)+note('训练模式，γ = 1、β = 0、ε = 10⁻⁵。绿框圈出参与统计的元素，橙色表示负数。')
    })
  })

  window.TransformerLabs.register('dl-residual', root => {
    mount(root,[['分支斜率 a',-1,1,.1,.1],['层数',1,8,1,3]],(a,n)=>{
      const p=a**n,q=(1+a)**n
      return bars([['普通层',a],['残差层',1+a,'success'],['普通堆叠',p],['残差堆叠',q,'success']])+result(`回传 ${n} 层后，普通路径 aⁿ = ${fmt(p)}，残差结构 (1+a)ⁿ = ${fmt(q)}。`)+note('取 F(x) = ax，输出端梯度为 1。跳跃连接让每层导数多了 1，但 a = −1 时两条路径恰好抵消。')
    })
  })

  window.TransformerLabs.register('dl-clip', root => {
    mount(root,[['最大范数',0,12,.5,5],['梯度 g₁',0,10,1,6]],(t,x)=>{
      const n=Math.hypot(x,8),s=Math.min(1,t/n),pt=(a,b)=>[28+11*a,148-11*b]
      return svg(path([[28,8],[28,148],[205,148]],'muted',1)+path(seq(61,i=>pt(t*Math.cos(i*Math.PI/120),t*Math.sin(i*Math.PI/120))),'warning')+path([pt(0,0),pt(x,8)])+dot(...pt(x,8),'brand',6)+path([pt(0,0),pt(x*s,8*s)],'success',3)+dot(...pt(x*s,8*s))+label(215,152,'g₁')+label(14,16,'g₂'))+
        result(`范数 ${fmt(n)}，缩放系数 ${fmt(s)}，新梯度 [${fmt(x*s)}, ${fmt(8*s)}]。`)+note('g₂ 固定为 8。橙弧为范数上限，蓝点是原梯度，绿点是裁剪结果。上限足够大时两点重合。')
    })
  })

})();
