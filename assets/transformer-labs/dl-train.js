(() => {
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const sum=a=>a.reduce((s,x)=>s+x,0)
  const fmt = x => x !== 0 && Math.abs(x) < 0.0005 ? x.toExponential(1) : String(+x.toFixed(3))
  const result=s=>`<div class="tl-result">${s}</div>`
  const note=s=>`<div class="tl-note">${s}</div>`

  // A list of choices creates a select. Numeric specs use min, max, step, default.
  function mount(root, specs, draw) {
    root.innerHTML='<div class="tl-controls dl-train-tools"></div><div class="dl-train-view" aria-live="polite"></div>'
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
      return `<div class="dl-train-row"><span>${name}</span><div style="--zero:${zero}%"><i style="left:${zero+Math.min(w,0)}%;width:${Math.abs(w)}%;background:var(--${color||(x<0?'warning':'brand')})"></i></div><span class="tl-num">${fmt(x)}</span></div>`
    }).join('')
  }
  const svg=(body,h=170)=>`<svg aria-hidden="true" viewBox="0 0 260 ${h}">${body}</svg>`
  const path=(pts,c='brand',w=2)=>`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--${c})" stroke-width="${w}"/>`
  const dot=(x,y,c='success',r=4)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="var(--${c})"/>`
  const label=(x,y,t)=>`<text x="${x}" y="${y}" text-anchor="middle" fill="var(--text)" font-size="13">${t}</text>`

  window.TransformerLabs.register('dl-forward', root => {
    mount(root,[['输入 x₁',-3,3,.5,1],['输入 x₂',-3,3,.5,2]],(x,y)=>{
      const a=(5*x+3*y+1)/10,b=(-4*x+8*y-2)/10,h=Math.max(a,0),g=Math.max(b,0)
      const output=.7*h+.5*g+.1
      const link=(from,to,value)=>path([from,to],value===0?'line':value<0?'warning':'brand',1+3*Math.abs(value))
      const left=[[30,40],[30,116]],mid=[[130,40],[130,116]],end=[230,78]
      const node=([u,v],key,value)=>dot(u,v,'panel',24)+
        `<circle cx="${u}" cy="${v}" r="24" fill="none" stroke="var(--muted)"/>`+
        label(u,v-4,key)+label(u,v+12,fmt(value))
      return svg(link(left[0],mid[0],.5*x)+link(left[0],mid[1],-.4*x)+
        link(left[1],mid[0],.3*y)+link(left[1],mid[1],.8*y)+
        link(mid[0],end,.7*h)+link(mid[1],end,.5*g)+
        node(left[0],'x₁',x)+node(left[1],'x₂',y)+node(mid[0],'h₁',h)+
        node(mid[1],'h₂',g)+node(end,'ŷ',output),155)+
        note('线宽表示各路加权贡献的绝对值，蓝正、橙负、灰零。节点包含偏置。')+
        bars([['z₁',a],['h₁',h,'success'],['z₂',b],['h₂',g,'success']],4)+
        result(`ŷ = ${fmt(.7*h)} + ${fmt(.5*g)} + 0.1 = ${fmt(output)}`)+
        note('绿色是 ReLU 后留下的信号。令 x₁ = 1、x₂ = −3，观察只剩偏置时的预测。')
    })
  })

  window.TransformerLabs.register('dl-loss', root => {
    mount(root,[['类别 0 分数',-4,6,.1,2],['真实类别',['0','1','2']]],(x,t)=>{
      const e=[x,1,.1].map(Math.exp),p=e.map(v=>v/sum(e))
      return bars(p.map((v,i)=>['类别 '+i,v,i===t?'success':'brand']),1,0)+result(`交叉熵 = −ln(${fmt(p[t])}) ≈ ${fmt(-Math.log(p[t]))}`)+note('其余分数固定为 1 和 0.1。绿色是真实类别的 Softmax 概率。计算使用未舍入的值。')
    })
  })

  window.TransformerLabs.register('dl-descent', root => {
    mount(root,[['学习率 η',0,1.1,.05,.1],['更新次数',0,10,1,2]],(lr,n)=>{
      const w=seq(n+1,i=>3-3*(1-2*lr)**i),m=Math.max(3,...w.map(x=>Math.abs(x-3)))
      const pt=x=>[130+105*(x-3)/m,140-120*((x-3)/m)**2],x=w[n]
      return svg(path([[15,140],[245,140]],'muted',1)+path(seq(101,i=>pt(3+m*(i/50-1))))+path(w.map(pt),'warning')+w.map(v=>dot(...pt(v),'warning',3)).join('')+dot(...pt(x))+label(130,160,'w = 3')+label(25,160,fmt(3-m))+label(235,160,fmt(3+m)))+
        result(`w = ${fmt(x)}，Loss = ${fmt((x-3)**2)}，梯度 = ${fmt(2*(x-3))}`)+note('从 w = 0 出发。蓝线为 (w−3)²，橙点为历次位置，绿点为当前值。坐标随轨迹扩展，η = 1 时等高往返。')
    })
  })

  window.TransformerLabs.register('dl-chain', root => {
    mount(root,[['w₁',-2,2,.25,1],['w₂',-3,3,.25,2],['目标 y',0,5,.5,3]],(a,b,y)=>{
      const z=2*a,h=Math.max(0,z),e=b*h-y,d=e*b*(z>0)
      return note(`x = 2，两偏置为 0。z₁ = ${z} → h = ${h} → ŷ = ${b*h} → L = ${fmt(e*e/2)}`)+
        bars([['∂L/∂ŷ',e],['× w₂',e*b],['× ReLU′',d],['× x',2*d,'success']])+
        result(`∂L/∂w₁ = ${e} × (${b}) × ${+(z>0)} × 2 = ${2*d}。∂L/∂w₂ = ${e} × ${h} = ${e*h}。`)+note(`每行显示乘完该因子后的梯度。两偏置梯度分别为 ${d} 和 ${e}。ReLU 在零点取导数 0。`)
    })
  })

  window.TransformerLabs.register('dl-momentum', root => {
    mount(root,[['动量 β',0,.95,.05,.8],['更新步',1,30,1,10]],(beta,n)=>{
      function run(b){
        let x=3,y=1,u=0,v=0
        const pts=[[x,y]]
        for(let i=0;i<n;i++){
          u=b*u+x;v=b*v+16*y
          x-=.11*u;y-=.11*v
          pts.push([x,y])
        }
        return pts
      }
      const a=run(0),b=run(beta),pt=([x,y])=>[130+x*34,85-y*66]
      const trace=(p,c)=>path(p.map(pt),c,1.6)+dot(...pt(p[n]),c)
      const loss=([x,y])=>fmt((x*x+16*y*y)/2)
      return svg([1,2,3].map(r=>`<ellipse cx="130" cy="85" rx="${34*r}" ry="${16.5*r}" fill="none" stroke="var(--line)"/>`).join('')+trace(a,'warning')+trace(b,'brand')+dot(130,85,'success',3))+
        result(`第 ${n} 步损失 · 橙色 SGD ${loss(a[n])}，蓝色 Momentum ${loss(b[n])}`)+note('横轴 x、纵轴 y。等高线对应 L = (x² + 16y²)/2。两者从 (3,1) 起步，η = 0.11，初速度为零，使用确定性梯度。绿点为最低点。')
    })
  })

})();
