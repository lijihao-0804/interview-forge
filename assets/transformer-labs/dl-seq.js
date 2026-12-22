(() => {
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const sum=a=>a.reduce((s,x)=>s+x,0)
  const fmt = x => x !== 0 && Math.abs(x) < 0.0005 ? x.toExponential(1) : String(+x.toFixed(3))
  const result=s=>`<div class="tl-result">${s}</div>`
  const note=s=>`<div class="tl-note">${s}</div>`

  // A list of choices creates a select. Numeric specs use min, max, step, default.
  function mount(root, specs, draw) {
    root.innerHTML='<div class="tl-controls dl-seq-tools"></div><div class="dl-seq-view" aria-live="polite"></div>'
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
      return `<div class="dl-seq-row"><span>${name}</span><div style="--zero:${zero}%"><i style="left:${zero+Math.min(w,0)}%;width:${Math.abs(w)}%;background:var(--${color||(x<0?'warning':'brand')})"></i></div><span class="tl-num">${fmt(x)}</span></div>`
    }).join('')
  }
  const svg=(body,h=170)=>`<svg aria-hidden="true" viewBox="0 0 260 ${h}">${body}</svg>`
  const path=(pts,c='brand',w=2)=>`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--${c})" stroke-width="${w}"/>`
  const dot=(x,y,c='success',r=4)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--${c})"/>`
  const label=(x,y,t)=>`<text x="${x}" y="${y}" text-anchor="middle" fill="var(--text)" font-size="13">${t}</text>`

  const tanh=Math.tanh
  window.TransformerLabs.register('dl-rnn', root => {
    mount(root,[['中间输入 x₂',-3,3,.5,2],['循环权重',-1,1,.1,.8]],(x,w)=>{
      let h=0
      const states=[1,x,1].map(v=>h=tanh(.5*v+w*h))
      const steps=states.map((v,i)=>{
        const u=43+87*i,prev=i===0?0:states[i-1]
        return label(u,15,'x'+(i+1)+' = '+[1,x,1][i])+path([[u,23],[u,52]],'muted',1)+
          (i?path([[u-87,53],[u,53]],w*prev<0?'warning':w*prev===0?'line':'brand',1+Math.abs(w*prev)*6):'')+
          dot(u,53,'success',6)+label(u,80,'h'+(i+1))
      }).join('')
      return svg(steps,90)+note('横线越粗，旧状态的加权贡献越大，蓝正、橙负、灰零。')+
        bars(states.map((v,i)=>['h'+(i+1),v]),1)+result(`h₃ = tanh(0.5 + ${w} × ${fmt(states[1])}) ≈ ${fmt(h)}`)+note('h₀ = 0，输入为 [1, '+x+', 1]。将循环权重设为 0，检查首尾状态是否相同。')
    })
  })

  window.TransformerLabs.register('dl-bptt', root => {
    mount(root,[['循环权重 w',-1.5,1.5,.1,.8],['各步输入 x',0,2,.1,.5],['末步 T',2,8,1,4]],(w,x,n)=>{
      const h=[0],g=[],terms=[]
      for(let t=1;t<=n;t++)h.push(tanh(x+w*h[t-1]))
      let d=h[n]-1
      for(let t=n;t>0;t--){
        g.push(['∂L/∂h'+t,d])
        const local=d*(1-h[t]**2)
        terms.push(['t'+t,local*h[t-1]])
        d=w*local
      }
      return note('从末步往回读 · 状态梯度')+bars(g)+note('各步对共享权重的贡献（独立标尺）')+bars(terms)+result(`h${n} = ${fmt(h[n])}，∂L/∂w = ${fmt(sum(terms.map(r=>r[1])))}`)+note('h₀ = 0，hₜ = tanh(x + whₜ₋₁)，L = (hT − 1)²/2。每步先乘 1−hₜ²，再乘旧状态得到权重贡献，乘 w 则继续回传。')
    })
  })

  window.TransformerLabs.register('dl-lstm', root => {
    mount(root,[['遗忘门 f',0,1,.1,.9],['输入门 i',0,1,.1,.5],['输出门 o',0,1,.1,.8],['候选记忆',-1,1,.1,.6]],(f,i,o,v)=>{
      const c=.8*f+i*v,h=o*tanh(c)
      const gate=(x,y,t,value)=>dot(x,y,'soft',16)+dot(x,y,'brand',14*Math.sqrt(value))+
        label(x,y+31,t+' = '+value)
      const stream=(a,b,value)=>path([a,b],value===0?'line':value<0?'warning':'success',1+6*Math.abs(value))
      return svg(stream([42,30],[130,30],.8*f)+stream([130,119],[130,30],i*v)+
        stream([130,30],[218,30],c)+stream([218,30],[218,119],tanh(c))+
        gate(42,30,'f',f)+gate(130,119,'i',i)+gate(218,119,'o',o)+
        dot(130,30,'panel',11)+label(130,35,'+')+label(31,113,'保留')+label(31,131,fmt(.8*f))+
        label(89,83,'写入 '+fmt(i*v))+label(218,16,'Cₜ '+fmt(c))+dot(218,77,'panel',20)+label(218,82,'tanh'),161)+
        note('蓝色圆面积表示开度。保留量和写入量在加号汇合，绿线为正、橙线为负。')+
        bars([['Cₜ',c,'success'],['tanh(Cₜ)',tanh(c)],['hₜ',h,'success']],1.8)+
        result(`Cₜ = ${fmt(.8*f)} + (${fmt(i*v)}) = ${fmt(c)}，hₜ = ${fmt(h)}`)+note('旧记忆为 0.8。直接指定各门的开度，0 和 1 表示极限。只关闭输出门时，记忆仍能保留。')
    })
  })

  window.TransformerLabs.register('dl-gru', root => {
    mount(root,[['更新门 z',0,1,.1,.7],['重置门 r',0,1,.1,.5],['输入项',-1,1,.1,-.4]],(z,r,x)=>{
      const v=tanh(x+.8*r),h=.8*z+(1-z)*v
      return bars([['重置后',.8*r],['候选',v],['旧贡献',.8*z],['新贡献',(1-z)*v],['hₜ',h,'success']],1)+
        result(`候选 = tanh(${x} + ${fmt(.8*r)}) ≈ ${fmt(v)}。新状态 = ${fmt(.8*z)} + (${fmt((1-z)*v)}) ≈ ${fmt(h)}`)+note('旧状态 0.8，循环系数 1。按本书约定 z 是保留比例。令 z = 1，再调 r，观察候选与最终状态。')
    })
  })

  window.TransformerLabs.register('dl-route', root => {
    mount(root,[['来源位置',1,5,1,1],['目标位置',1,5,1,5]],(a,b)=>{
      const x=i=>22+54*(i-1),ok=b>=a
      const row=y=>seq(5,i=>dot(x(i+1),y,i+1===a?'warning':i+1===b?'success':'muted',6)+label(x(i+1),y+21,i+1)).join('')
      return svg(label(130,15,'单向 RNN')+path([[22,39],[238,39]],'line')+(ok?path([[x(a),39],[x(b),39]],'brand',4):'')+row(39)+label(130,89,'无掩码自注意力')+(
        a===b?'':`<path d="M${x(a)} 137 Q${(x(a)+x(b))/2} 64 ${x(b)} 137" stroke="var(--brand)" fill="none" stroke-width="2"/>`)+row(137))+
        result(`位置 ${a} → ${b}。单向 RNN ${ok?b-a+' 次跨步':'无法访问未来输入'}，自注意力${a===b?'无需跨位置':'一层即可直接连接'}。`)+note('橙点是来源，绿点是目标。蓝线仅表示可用路径，实际贡献还取决于权重。')
    })
  })

  window.TransformerLabs.register('dl-qkv', root => {
    mount(root,[['查询 q₁',-4,4,.5,2],['查询 q₂',-4,4,.5,1],['首个值 v₁',-3,3,.5,2],['缩放',['除以 √2','不缩放']]],(x,y,v,k)=>{
      const scores=[x,y,-x,-y].map(z=>z/(k?1:Math.SQRT2)),e=scores.map(Math.exp),p=e.map(z=>z/sum(e)),values=[v,1,-1,0],parts=p.map((z,i)=>z*values[i])
      return note('四个键依次为 (1,0)、(0,1)、(−1,0)、(0,−1)。条长表示 Softmax 权重。')+bars(p.map((z,i)=>['位置 '+(i+1),z]),1,0)+
        note(`分数 [${scores.map(fmt).join(', ')}] · 下图是权重乘以各自的值`)+bars(parts.map((z,i)=>['v = '+values[i],z]),3)+result(`加权和 = ${fmt(sum(parts))}。只调 v₁，权重保持不变。`)
    })
  })

})();
