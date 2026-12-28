/* Camera travel in a field of stars. All positions are measured in CSS pixels. */
window.AnnualSky = function (canvas) {
  "use strict";
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const tau = Math.PI * 2, rand = Math.random;
  const clamp = x => Math.min(1, Math.max(0, x));
  let w,h,dpr,scene="cover",run=true,raf=0,elapsed=0,previous=0,journey=0,dir=1;
  let mx=0,my=0,px=0,py=0,targets=[],stars=[],start=[],camera=0;
  const gold = "#ffcf74", silver = "#97ceff";
  const ease = p => p*p*(3-2*p);
  const specks = Array.from({length:175},()=>({
    phase:rand(),deviation:(rand()-.5)*2,spin:rand()*tau, amplitude:rand(),speed:.5+rand()*.55
  }));
  const flare = (color) => {
    const layer=document.createElement("canvas");
    layer.width=layer.height=72;
    const g=layer.getContext("2d");
    const glow=g.createRadialGradient(36,36,0,36,36,36);
    glow.addColorStop(0,"#fffdea");glow.addColorStop(.09,color);
    glow.addColorStop(.28,color+"70");glow.addColorStop(1,color+"00");
    g.fillStyle=glow;g.fillRect(0,0,72,72);
    return layer;
  };
  const warm=flare(gold), cool=flare(silver);
  function shine(x,y,r,k,kind) {
    if (r<.1 || k<=.01) return;
    ctx.globalAlpha=clamp(k);
    ctx.drawImage(kind,x-r,y-r,r*2,r*2);
  }
  function pin(x,y,size,intensity) {
    shine(x,y,size*1.6,intensity*.8,warm);
    ctx.globalAlpha=clamp(intensity);
    ctx.fillStyle="#fff6cb";ctx.beginPath();
    for(let i=0;i<8;i++) {
      const r=size*(i%2?.13:1);
      ctx.lineTo(x+Math.cos(tau*i/8)*r,y+Math.sin(tau*i/8)*r);
    }
    ctx.fill();
  }

  // Match days by ISO key before the outgoing layout becomes inert. The overlay
  // is only painted during a flight and never receives pointer events.
  const sheet=document.getElementById("flight");
  const fx=sheet?.getContext("2d");
  let flight=null;
  function lights(page) {
    const points=new Map();
    for(const node of page.querySelectorAll(".orb-day.on,.mini .day.lit")) {
      const box=node.getBoundingClientRect();
      if(box.width) points.set(node.dataset.date,[box.x+box.width/2,box.y+box.height/2]);
    }
    return points;
  }
  function capture(page,to) {
    if (!run || !page || !fx) return;
    const from=page.dataset.id;
    const paired=from==="overview" && to==="calendar" || from==="calendar" && to==="overview";
    return {from,to,points:paired?lights(page):null};
  }
  function prepareFlight(origin,page) {
    if (flight) fx.clearRect(0,0,w,h);
    flight=null;
    if (!origin || !run) return;
    const {from,to,points}=origin;
    const opening=from==="cover" && to==="overview";
    const closing=to==="end";
    const lunar=(from==="rhythm" && to==="latest") || (from==="latest" && to==="rhythm");
    if (!opening && !closing && !lunar && !points) return;
    const small=w<=760 || h>=w;
    const spine=[w*(small?.49:.668),h*(small?.71:.695)];
    const paths=[];
    if (opening || points) {
      for (const [key,b] of lights(page)) {
        const a=opening?spine:points.get(key);
        if (!a) continue;
        const day=Number(key.slice(-2)),month=Number(key.slice(5,7));
        const side=Math.sin(day*7.1+month*1.3);
        paths.push({a,b,side,wait:opening?.14*(day%7)/7+month*.01:month*.012,
          gold:opening || day%4===0});
      }
    }
    flight={paths,opening,closing,lunar,spine};
  }
  function fire(x,y,size,brightness,kind=warm) {
    fx.globalAlpha=clamp(brightness);
    fx.drawImage(kind,x-size,y-size,size*2,size*2);
  }
  function wing(p) {
    // A folded plane banks along the tangent of the closing arc.
    const path=t=>[w*(-.09+1.25*t),h*(.77-.67*t-.19*Math.sin(t*tau))];
    const [x,y]=path(p), [nx,ny]=path(p+.005);
    const size=Math.min(w,h)*(.029+.065*Math.sin(Math.PI*p));
    fx.save();
    fx.lineCap="round";
    for (let i=0;i<50;i++) {
      const k=p-i*.009, a=path(k), b=path(k-.009);
      fx.beginPath();fx.moveTo(...a);fx.lineTo(...b);
      fx.globalAlpha=(1-i/50)*.8;fx.strokeStyle="#ffde92";fx.lineWidth=(1-i/50)*2.4;fx.stroke();
      if (i%2===0) fire(a[0],a[1]+Math.sin(i*67)*i*.4,5+i*.25,(1-i/50)*.6);
    }
    fire(x,y,size*2.3,.55);
    fx.translate(x,y);fx.rotate(Math.atan2(ny-y,nx-x));fx.scale(size,size);
    const bank=.5+.46*Math.sin(p*tau+.8);
    fx.globalAlpha=.98;
    for(const [color,c,d] of [["#ffe7ad",-.83,-.59*bank],["#e79149",-.58,.24],["#fff5d4",-.9,.73*bank]]) {
      fx.beginPath();fx.moveTo(1,0);fx.lineTo(c,d);fx.lineTo(-.39,-.08);fx.closePath();
      fx.fillStyle=color;fx.fill();
    }
    fx.restore();
  }
  function transit(p) {
    if (!flight) return;
    fx.clearRect(0,0,w,h);
    if (p>=1) {flight=null;return;}
    const {paths,opening,closing,lunar,spine}=flight;
    const fade=Math.sin(p*Math.PI),scale=Math.min(w,h);
    if (closing) wing(p);
    if (lunar) {
      const x=w*(w>h?.727:.51),y=h*(w>h?.33:.58);
      for(let i=0;i<7;i++) {
        const t=clamp((p-.038*i)*1.28);
        if(!t || t===1) continue;
        fx.lineWidth=i===0?2:1;fx.globalAlpha=(1-t)*Math.sin(t*Math.PI)*.76;
        fx.strokeStyle=i%2?gold:silver;fx.beginPath();
        const a=t*3.6+i*.64;
        fx.arc(x,y,scale*(.09+1.15*t*t),a,a+Math.PI*1.6);fx.stroke();
      }
      fire(x,y,scale*(.1+.46*p),.46*fade,cool);
    }
    if (opening) {
      const [x,y]=spine;
      fire(x,y,scale*.21,.92*fade);
      for(let i=0;i<19;i++) {
        const t=clamp((p-i*.009)*1.45);
        const tilt=(i-9)/9, reach=scale*t;
        fx.strokeStyle=gold;fx.globalAlpha=Math.sin(t*Math.PI)*.36;
        fx.beginPath();fx.moveTo(x,y);
        fx.bezierCurveTo(x+reach*.1,y-reach*.38,x+reach*tilt*.4,y-reach*.15,
          x+reach*tilt*.64,y-reach*(.78-.35*tilt*tilt));
        fx.lineWidth=.5+(i%3)*.4;fx.stroke();
      }
    }
    for (const {a,b,side,wait,gold:isGold} of paths) {
      const q=clamp((p-wait)/.77);
      if (!q || q===1) continue;
      const k=ease(q), arc=Math.sin(k*Math.PI);
      const x=a[0]+(b[0]-a[0])*k+side*scale*.18*arc;
      const y=a[1]+(b[1]-a[1])*k-scale*arc*(.13+side*.11);
      const radius=(w<600?5:8)*(1+arc*(.75+side*.6));
      fire(x,y,radius,Math.sin(q*Math.PI)**.45,isGold?warm:cool);
      if (q>.77) fire(b[0],b[1],radius*1.4,(1-q)*2,isGold?warm:cool);
    }
    fx.globalAlpha=1;
  }
  function fit() {
    dpr=Math.min(devicePixelRatio||1,1.75);
    w=canvas.clientWidth;h=canvas.clientHeight;
    canvas.width=w*dpr;canvas.height=h*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);
    if(fx) {
      sheet.width=w*dpr;sheet.height=h*dpr;
      fx.setTransform(dpr,0,0,dpr,0,0);
      flight=null;
    }
    const n=Math.min(740,Math.max(260,Math.round(w*h/1750)));
    stars=Array.from({length:n},()=>({
      x:(rand()-.5)*1.8,y:(rand()-.5)*1.8,z:rand(),size:.35+rand()*.97,
      speed:rand()*1.5+.4,seed:rand()*tau,kind:rand()<.2?warm:cool
    }));
    start=[];journey=-5000;
    draw();
  }
  function sceneChange(id,forward,origin) {
    scene=id;dir=forward?1:-1;journey=elapsed;
    const page=document.querySelector(".scene.here");
    prepareFlight(origin,page);
    const points=page?.querySelectorAll(".day.lit,.orb-day.on,.timeline li svg,.track i,.histogram i,.words button svg,.seal svg,[data-paper] svg");
    // Snapshot the chart once. No layout reads are needed in the frame loop.
    targets=Array.from(points||[]).filter(el=>el.getClientRects().length).map(el=>{
      const b=el.getBoundingClientRect();
      return [el.matches(".track i")?b.right:b.x+b.width/2,el.matches(".histogram i")?b.top:b.y+b.height/2];
    });
    start=specks.map(()=>[w*(.45+rand()*.6),rand()*h]);
    if (id==="ac" || id==="persona" || id==="overview") {
      const b=page.querySelector(".visual")?.getBoundingClientRect();
      if (b) targets=specks.map((_,i)=>[b.x+b.width/2+Math.cos(i*2.4)*b.height*.405,b.y+b.height/2+Math.sin(i*2.4)*b.height*.405]);
    }
    draw();
  }
  function dust(t) {
    const mobile=w<=760 && h>w || h>=w;
    const ox=w*(mobile?.489:.668),oy=h*(mobile?.708:.695);
    const scale=Math.min(w,h);
    // Two linked bends carry bright motes out of the spine toward the plane.
    for(const s of specks) {
      const u=(s.phase+t*.105*s.speed)%1, v=Math.sin(u*Math.PI);
      const radius=.004+s.amplitude*.026;
      const x=ox+scale*(mobile?.45:.57)*(.55*u+.135*Math.sin(u*8.4)-.09*Math.sin(u*4.5))+
        s.deviation*scale*radius*Math.cos(s.spin+t);
      const y=oy-h*(mobile?.274:.59)*u+Math.sin(t*.6+s.spin)*scale*radius;
      shine(x,y,s.amplitude*5+2,v*(.6+.4*Math.cos(t*3+s.spin)),warm);
      if(s.amplitude>.97) pin(x,y,3+Math.sin(s.spin+t)*2,v*.9);
    }
    shine(ox,oy,scale*.105,.28+.1*Math.sin(t*1.8),warm);
  }
  function draw(now=0) {
    cancelAnimationFrame(raf);raf=0;
    if (!w || !h || document.hidden) return;
    const live=run && !document.hidden;
    if (live) raf=requestAnimationFrame(draw);
    if (now && previous && now-previous<1000/62) return;
    const dt=now&&previous?Math.min(54,now-previous):0;
    previous=now;
    if (live) elapsed+=dt;
    const t=elapsed*.001,progress=live?clamp((elapsed-journey)/1480):1;
    const zoom=Math.pow(Math.sin(Math.PI*progress),3);
    px+=(mx-px)*.045;py+=(my-py)*.045;
    camera+=live?dt*(.000008+.00073*zoom*dir):0;
    const centerX=w*(w>h?.64:.50),centerY=h*.50;
    ctx.clearRect(0,0,w,h);
    ctx.lineCap="round";
    for (const s of stars) {
      const z=((s.z-camera)%1+1)%1,scale=.58/(.1+z);
      const u=s.x*w*scale, v=s.y*h*scale;
      const x=centerX+u+px*23*scale, y=centerY+v+py*16*scale;
      if(x < -12 || x>w+12 || y< -12 || y>h+12) continue;
      const a=(.54+.33*Math.sin(t*s.speed+s.seed))*clamp((1-z)*8)*clamp(z*12);
      const size=s.size*Math.min(2.2,scale);
      if(zoom>.03) {
        const k=zoom*dir*.19*scale;
        ctx.globalAlpha=a*zoom*.66;ctx.strokeStyle=s.kind===warm?gold:silver;ctx.lineWidth=Math.max(.4,size*.78);
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-u*k,y-v*k);ctx.stroke();
      }
      if(s.size>1.29 && scale>.8) pin(x,y,size*3,a*.9);
      else if(size>1) shine(x,y,size*3.6,a,s.kind);
      else {
        ctx.globalAlpha=a;ctx.fillStyle=s.kind===warm?gold:silver;
        ctx.fillRect(x,y,size*1.55,size*1.55);
      }
    }
    if(scene==="cover") dust(t);
    transit(progress);
    if (!flight && progress<1 && targets.length && start.length) {
      specks.forEach((s,i)=>{
        const k=ease(clamp((progress-.06-s.phase*.2)/.74));
        const [ax,ay]=start[i], [bx,by]=targets[i%targets.length];
        const arc=Math.sin(k*Math.PI);
        shine(ax+(bx-ax)*k+arc*w*.17*s.deviation,ay+(by-ay)*k-arc*h*.24,
          3+8*k,arc*.58,s.amplitude>.5?warm:cool);
      });
    }
    if (scene!=="end") {
      const f=(t%9.6)/1.7;
      if(f<1){
        const x=w*(.95-f*.67),y=h*(.03+.34*f);
        const tail=ctx.createLinearGradient(x,y,x+w*.14,y-h*.07);
        tail.addColorStop(0,"#ffefb4");tail.addColorStop(1,"#ffefb400");
        ctx.globalAlpha=Math.sin(f*Math.PI)*.85;ctx.strokeStyle=tail;ctx.lineWidth=1;
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+w*.14,y-h*.07);ctx.stroke();
        shine(x,y,9,Math.sin(f*Math.PI),warm);
      }
    }
    ctx.globalAlpha=1;
  }
  window.addEventListener("pointermove",e=>{
    if (e.pointerType!=="mouse" || !run) return;
    mx=e.clientX/w-.5;my=e.clientY/h-.5;
  },{passive:true});
  window.addEventListener("resize",fit);
  document.addEventListener("visibilitychange",()=>{previous=0;draw();});
  fit();
  return {capture,scene:sceneChange,motion(enabled){run=enabled;previous=0;if(!enabled)journey=-5000;draw();}};
};
