/* A page preview owns the worker and the draft. OCR never grants permission. */
(function () {
  "use strict";
  function node(tag, label="") {
    const el=document.createElement(tag);
    el.textContent=label;
    if (tag==="button") {el.type="button"; el.className="button";}
    return el;
  }
  function attach(details, canvas, label, apply) {
    const controls=node("div"), draft=node("textarea"), status=node("p"), use=node("button",label);
    const run=node("button","识别此页"), stop=node("button","取消识别"), pick=node("select");
    const frame=node("div"), mark=node("div");
    controls.className="pm-scan"; frame.className="pm-page-image"; mark.className="pm-crop";
    mark.setAttribute("aria-hidden","true"); status.setAttribute("role","status");
    pick.setAttribute("aria-label","识别区域");
    for (const text of ["整页","左栏","右栏","手动框选"]) pick.add(new Option(text,text));
    draft.setAttribute("aria-label","核对识别文字"); draft.autocomplete="off"; draft.spellcheck=false;
    canvas.replaceWith(frame); frame.append(canvas,mark);
    controls.append(pick,run,stop,status,draft,use); details.append(controls);
    let operation, rect, anchor;
    function reset() {
      operation?.abort(); operation=null;
      draft.value=""; draft.hidden=stop.hidden=use.hidden=true;
      run.disabled=pick.disabled=false; rect=anchor=null; mark.hidden=true;
      frame.classList.remove("pm-drag");pick.selectedIndex=0;
      status.textContent="简体中文和英文识别在本机完成，首次使用会加载识别包。请核对人名、数字和单位。";
      run.textContent="识别此页";
    }
    function draw(box) {
      rect=box;
      mark.hidden=!box;
      if (box) Object.assign(mark.style,{left:box.x*100+"%",top:box.y*100+"%",
        width:box.w*100+"%",height:box.h*100+"%"});
    }
    pick.onchange=()=>{
      const mode=pick.selectedIndex;
      frame.classList.toggle("pm-drag",mode===3);
      draft.value=""; draft.hidden=use.hidden=true;
      draw(mode===1||mode===2 ? {x:mode===2 ? .5 : 0,y:0,w:.5,h:1}:null);
      run.textContent=mode?"识别选区":"识别此页";
      status.textContent=mode===3?"在原页上拖动，框住要识别的文字。":"识别后请核对文字。";
    };
    function point(e) {
      const box=canvas.getBoundingClientRect(), bound=v=>Math.min(1,Math.max(0,v));
      return [bound((e.clientX-box.left)/box.width),bound((e.clientY-box.top)/box.height)];
    }
    canvas.onpointerdown=e=>{
      if (pick.selectedIndex!==3 || operation || !e.isPrimary) return;
      canvas.setPointerCapture(e.pointerId); anchor=point(e); draw(null);
      draft.value="";draft.hidden=use.hidden=true;
    };
    canvas.onpointermove=e=>{
      if (!anchor || !canvas.hasPointerCapture(e.pointerId)) return;
      const [x,y]=point(e), [a,b]=anchor;
      draw({x:Math.min(x,a),y:Math.min(y,b),w:Math.abs(x-a),h:Math.abs(y-b)});
    };
    canvas.onlostpointercapture=()=>{anchor=null;};
    stop.onclick=reset;
    use.onclick=()=>{
      if (draft.value.trim() && details.open && details.isConnected && !operation && apply(draft.value.trim())!==false) reset();
    };
    run.onclick=async()=>{
      if (operation || !details.open || !canvas.width || !canvas.height) return;
      let region;
      if (pick.selectedIndex) {
        if (!rect || rect.w*canvas.width<24 || rect.h*canvas.height<16) {
          status.textContent="请先框选完整的一行或一段文字。";return;
        }
        region={x:Math.floor(rect.x*canvas.width),y:Math.floor(rect.y*canvas.height),
          width:Math.floor(rect.w*canvas.width),height:Math.floor(rect.h*canvas.height)};
      }
      const job=new AbortController(); operation=job;
      const current=()=>job===operation && details.isConnected && details.open;
      run.disabled=pick.disabled=draft.hidden=use.hidden=true; stop.hidden=false;
      status.textContent="正在准备本机识别…";
      try {
        const result=await window.ForgeOCR.recognize(canvas,{signal:job.signal,region,
          onProgress:n=>{if (current()) status.textContent="正在识别 "+Math.round(100*n)+"%";}});
        if (!current()) return;
        draft.value=result.text; draft.hidden=use.hidden=false;
        status.textContent=!draft.value.trim()?"未识别到文字，可以手动补录。":
          (result.confidence<75?"识别把握较低。":"")+"请对照原件修改，去除个人信息后再使用。";
      } catch {if (current()) status.textContent="未能识别，可调整选区或手动补录。";}
      finally {if (current()) {operation=null;run.disabled=pick.disabled=false;stop.hidden=true;}}
    };
    details.addEventListener("toggle",()=>{if (!details.open) reset();});
    reset();
    return reset;
  }
  window.ForgeScan=Object.freeze({attach});
})();
