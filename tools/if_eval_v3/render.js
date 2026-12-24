// Installed only by the external driver. Do not count the assistant bubble,
// an empty card, the launch control, a loading iframe or an offscreen component.
() => {
  const composer = document.getElementById("composer");
  const transcript = document.getElementById("messages");
  composer.addEventListener("submit", () => {
    const start = performance.now();
    const selectors = [
      ".coach-unit-body button[aria-pressed]", ".coach-diagram svg", ".coach-cell",
      ".teach-stage:not(:empty)", '.coach-player[aria-busy="false"] iframe'
    ].map(s=>".message.assistant .teach-reply " + s).join(",");
    let revealed = false;
    // Measure the actual clipped surface, including nested scrollports and
    // the composer. The screenshot driver also checks the selected surface.
    const bounds = el => {
      const b = el.getBoundingClientRect();
      let left = Math.max(0,b.left), top = Math.max(0,b.top);
      let right = Math.min(innerWidth,b.right), bottom = Math.min(innerHeight,b.bottom);
      for (let p=el.parentElement; p; p=p.parentElement) {
        const style = getComputedStyle(p);
        if (style.overflowX === "visible" && style.overflowY === "visible") continue;
        const a = p.getBoundingClientRect();
        if (style.overflowX !== "visible") {
          left = Math.max(left,a.left+p.clientLeft);
          right = Math.min(right,a.left+p.clientLeft+p.clientWidth);
        }
        if (style.overflowY !== "visible") {
          top = Math.max(top,a.top+p.clientTop);
          bottom = Math.min(bottom,a.top+p.clientTop+p.clientHeight);
        }
        if (p === transcript) break;
      }
      return {left,top,right,bottom,width:b.width,height:b.height};
    };
    window.checkComponentSurface = async el => {
      el.scrollIntoView({behavior:"instant",block:"center",inline:"nearest"});
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      if (document.hidden || !el.checkVisibility({opacityProperty:true,visibilityProperty:true})) return null;
      const {left,top,right,bottom,width,height} = bounds(el);
      if (right-left < 2 || bottom-top < 2) return null;
      const center = (left+right)/2;
      const hit = y=>el.contains(document.elementFromPoint(center,y));
      if (!hit((top+bottom)/2)) return null;
      const full = right-left >= width-2 && bottom-top >= height-2 && hit(top+1) && hit(bottom-1);
      return {full, visibleWidth:Math.round(right-left), visibleHeight:Math.round(bottom-top)};
    };
    window.revealFirstComponent = () => {
      if (window.componentPaint) return;
      const target = transcript.querySelector(selectors);
      if (target) {
        revealed = true;
        target.scrollIntoView({behavior:"instant",block:"center",inline:"nearest"});
      }
    };
    function frame() {
      if (!document.hidden) {
        for (const el of transcript.querySelectorAll(selectors)) {
          if (!el.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
          const {left,top,right,bottom} = bounds(el);
          if (right-left < 2 || bottom-top < 2) continue;
          const hit = document.elementFromPoint((left+right)/2, (top+bottom)/2);
          if (!hit || !el.contains(hit)) continue;
          window.componentPaint = {ms:Math.round(performance.now()-start),
            revealed, kind:el.closest(".coach-unit-card")?.dataset.kind ||
              (el.tagName==="IFRAME"?"animation":"example"), interacted:!!window.startedActing};
          return;
        }
      }
      if (performance.now()-start < 145000) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }, {capture:true,once:true});
}
