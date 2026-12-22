(() => {
  const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const sum=a=>a.reduce((s,x)=>s+x,0)
  const fmt = x => x !== 0 && Math.abs(x) < 0.0005 ? x.toExponential(1) : String(+x.toFixed(3))
  const result=s=>`<div class="tl-result">${s}</div>`
  const note=s=>`<div class="tl-note">${s}</div>`

  // A list of choices creates a select. Numeric specs use min, max, step, default.
  function mount(root, specs, draw) {
    root.innerHTML='<div class="tl-controls dl-cnn-tools"></div><div class="dl-cnn-view" aria-live="polite"></div>'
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
  function grid(title,a,n,focus=()=>false,scale=Math.max(...a.map(Math.abs))||1){
    return `<div class="dl-cnn-map">${title}<div style="grid-template-columns:repeat(${n},1fr)">${a.map((x,i)=>`<span style="--tone:var(--${x<0?'warning':'brand'});--v:${(typeof x==="number"?Math.abs(x):0)/scale*34}%;${focus(i)?'outline:2px solid var(--success);outline-offset:-2px':''}">${typeof x==='number'?fmt(x):x}</span>`).join('')}</div></div>`
  }
  const maps=(...items)=>'<div class="dl-cnn-maps">'+items.join('')+'</div>'

  const image=seq(25,i=>+(i%5<3))
  const inside=(i,n,r,c,k)=>Math.floor(i/n)>=r&&Math.floor(i/n)<r+k&&i%n>=c&&i%n<c+k
  window.TransformerLabs.register('dl-kernel', root => {
    mount(root,[['卷积核',['左亮右暗','上亮下暗','左暗右亮']],['窗口行',1,3,1,1],['窗口列',1,3,1,2],['亮区宽度',0,5,1,3]],(k,r,c,w)=>{
      const a=image.map((_,i)=>+(i%5<w)),kernel=seq(9,i=>k===1?1-Math.floor(i/3):(1-i%3)*(k===2?-1:1))
      const prod=j=>kernel.map((v,i)=>v*a[(Math.floor(j/3)+Math.floor(i/3))*5+j%3+i%3])
      const j=3*(r-1)+c-1,out=seq(9,i=>sum(prod(i)))
      return maps(grid('输入',a,5,i=>inside(i,5,r-1,c-1,3)),grid('卷积核',kernel,3),grid('逐元素乘积',prod(j),3),grid('特征图',out,3,i=>i===j,3))+
        result(`第 ${r} 行第 ${c} 列，九项相加 = ${out[j]}。`)+note('绿框对应同一次计算。橙色为负，蓝色为正。按 PyTorch 的互相关计算，不翻转卷积核，偏置为 0。')
    })
  })

  window.TransformerLabs.register('dl-stride', root => {
    mount(root,[['步长 S',1,3,1,2],['填充 P',0,1,1,1],['扫描进度 %',0,100,1,0]],(s,p,f)=>{
      const n=5+2*p,m=Math.floor((n-3)/s)+1,j=Math.round(f*(m*m-1)/100)
      const a=seq(n*n,i=>inside(i,n,p,p,5)?image[(Math.floor(i/n)-p)*5+i%n-p]:0)
      const hit=(i,t)=>inside(i,n,s*Math.floor(t/m),s*(t%m),3)
      const out=seq(m*m,t=>sum(a.filter((_,i)=>hit(i,t))))
      return maps(grid('含填充的输入',a,n,i=>hit(i,j)),grid('输出',out,m,i=>i===j,9))+
        result(`边长 ⌊(${n} − 3) / ${s}⌋ + 1 = ${m}。第 ${j+1}/${m*m} 个窗口的和为 ${out[j]}。`)+note('对原图四周各补 P 圈零，改用全 1 的 3×3 核。按行扫描，放不下完整窗口的尾部跳过。')
    })
  })

  window.TransformerLabs.register('dl-pool', root => {
    mount(root,[['聚合',['最大值','平均值']],['窗口',['左上','右上','左下','右下']],['第 2 行第 2 列',0,10,1,6]],(k,j,x)=>{
      const a=[1,3,2,4,5,x,1,2,7,2,8,3,1,4,2,9],hit=(i,t)=>inside(i,4,2*Math.floor(t/2),2*(t%2),2)
      const pick=t=>a.filter((_,i)=>hit(i,t))
      const out=seq(4,t=>k?sum(pick(t))/4:Math.max(...pick(t)))
      return maps(grid('输入',a,4,i=>hit(i,j),10),grid('池化结果',out,2,i=>i===j,10))+
        result(`${k?'求平均':'取最大'} [${pick(j).join(', ')}] → ${out[j]}`)+note('窗口 2×2，步长 2。把原值 6 降到 5 以下，比较两种池化对同一变化的响应。')
    })
  })

  window.TransformerLabs.register('dl-field', root => {
    mount(root,[['卷积层数',1,3,1,2],['首层步长',1,2,1,1]],(n,s)=>{
      const size=3+2*(n-1)*s
      // Count paths to one central output along one axis, then take the outer product.
      let counts=[1]
      for(let l=n;l>0;l--){
        const step=l===1?s:1,next=Array((counts.length-1)*step+3).fill(0)
        counts.forEach((v,i)=>{for(let j=0;j<3;j++)next[i*step+j]+=v})
        counts=next
      }
      const val=i=>counts[i-(11-size)/2]||0
      const hits=seq(121,i=>val(i%11)*val(Math.floor(i/11)))
      return maps(grid('输入平面 · 路径数',hits,11,i=>i===60))+
        result(`感受野边长 3 + ${n-1} × 2 × ${s} = ${size}，覆盖 ${size**2} 个像素。`)+note('每层用 3×3 核，后续步长为 1。图为以绿框为中心的局部区域，数字表示到同一输出的路径数，深浅按本图最大值缩放，不代表实际权重。')
    })
  })

})();
