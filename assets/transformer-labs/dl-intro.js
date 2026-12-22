(() => {
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const fmt = x => x !== 0 && Math.abs(x) < 0.0005 ? x.toExponential(1) : String(+x.toFixed(3))
  const result=s=>`<div class="tl-result">${s}</div>`
  const note=s=>`<div class="tl-note">${s}</div>`

  // A list of choices creates a select. Numeric specs use min, max, step, default.
  function mount(root, specs, draw) {
    root.innerHTML='<div class="tl-controls dl-intro-tools"></div><div class="dl-intro-view" aria-live="polite"></div>'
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
      return `<div class="dl-intro-row"><span>${name}</span><div style="--zero:${zero}%"><i style="left:${zero+Math.min(w,0)}%;width:${Math.abs(w)}%;background:var(--${color||(x<0?'warning':'brand')})"></i></div><span class="tl-num">${fmt(x)}</span></div>`
    }).join('')
  }
  const svg=(body,h=170)=>`<svg aria-hidden="true" viewBox="0 0 260 ${h}">${body}</svg>`
  const path=(pts,c='brand',w=2)=>`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--${c})" stroke-width="${w}"/>`
  const dot=(x,y,c='success',r=4)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--${c})"/>`
  const label=(x,y,t)=>`<text x="${x}" y="${y}" text-anchor="middle" fill="var(--text)" font-size="13">${t}</text>`
  function grid(title,a,n,focus=()=>false,scale=Math.max(...a.map(Math.abs))||1){
    return `<div class="dl-intro-map">${title}<div style="grid-template-columns:repeat(${n},1fr)">${a.map((x,i)=>`<span style="--tone:var(--${x<0?'warning':'brand'});--v:${(typeof x==="number"?Math.abs(x):0)/scale*34}%;${focus(i)?'outline:2px solid var(--success);outline-offset:-2px':''}">${typeof x==='number'?fmt(x):x}</span>`).join('')}</div></div>`
  }
  const maps=(...items)=>'<div class="dl-intro-maps">'+items.join('')+'</div>'

  window.TransformerLabs.register('dl-neuron', root => {
    mount(root,[['权重 w₁',-1,1,.1,.8],['偏置 b',-1,1,.1,-.5]],(w,b)=>{
      const z=(10*w+1+10*b)/10
      return bars([['w₁ × 1',w],['0.2 × 0.5',.1],['偏置',b],['总和 z',z,'success']],2.1)+result(`z = ${fmt(z)}，阶跃输出 ${Number(z>=0)}。`)+note('输入固定为 (1, 0.5)。橙色项抵消正贡献，绿条表示总和。z ≥ 0 判为 1。')
    })
  })

  window.TransformerLabs.register('dl-xor', root => {
    mount(root,[['下界',0,2,.1,.5],['上界',0,2,.1,1.5]],(lo,hi)=>{
      const pos=[[0,1],[1,1],[0,0],[1,0]],s=pos.map(([x,y])=>x+y)
      const a=s.map(v=>+(v>=lo)),b=s.map(v=>+(v<=hi)),out=a.map((v,i)=>v*b[i])
      return maps(grid('输入 (x₁,x₂)',pos.map(p=>p.join(',')),2,()=>false,1),grid('下界通过',a,2),grid('上界通过',b,2),grid('AND 输出',out,2,i=>out[i]!==s[i]%2))+
        result(`命中 ${out.filter((v,i)=>v===s[i]%2).length}/4。两层合起来只接受 ${lo} ≤ x₁+x₂ ≤ ${hi} 的点。`)+note('四幅图位置一一对应。默认两道门分别实现 OR 和 NAND。描边标出与 XOR 不符的点。')
    })
  })

  window.TransformerLabs.register('dl-activation', root => {
    mount(root,[['激活',['Sigmoid','Tanh','ReLU']],['输入 z',-6,6,.1,1]],(k,z)=>{
      const f = [x => 1/(1+Math.exp(-x)), Math.tanh, x => Math.max(0,x)][k]
      const y=f(z),d=[y*(1-y),1-y*y,+(z>0)][k]
      const pt=x=>[130+18*x,90-(k===2?11:65)*f(x)]
      const [u,v]=pt(z)
      return svg(path([[22,90],[238,90]],'muted',1)+path([[130,14],[130,156]],'muted',1)+path(seq(121,i=>pt(i/10-6)))+
        (k===2&&!z?'':path([-1,1].map(t=>[u+t*18,v-t*d*(k===2?11:65)]),'warning'))+dot(u,v)+label(22,109,'−6')+label(238,109,'6')+label(145,14,k===2?6:1))+
        result(`输出 ${fmt(y)}，局部导数 ${k===2&&!z?'不存在（训练时常取 0）':fmt(d)}。`)+note('绿点为当前输出，橙线为切线。横轴为 z，ReLU 使用更大的纵轴范围。')
    })
  })

})();
