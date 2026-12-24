// Installed only by the external driver. Do not count the assistant bubble,
// an empty card, the launch control, a loading iframe or an offscreen component.
() => {
  const composer = document.getElementById("composer");
  const transcript = document.getElementById("messages");
  composer.addEventListener("submit", () => {
    const start = performance.now();
    const selectors = [
      ".coach-unit-body button[aria-pressed]", ".coach-motion-frame:not(:empty)",
      ".teach-stage:not(:empty)", '.coach-player[aria-busy="false"] iframe'
    ].map(s=>".message.assistant .teach-reply " + s).join(",");
    let revealed = false;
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
        const a = transcript.getBoundingClientRect();
        for (const el of transcript.querySelectorAll(selectors)) {
          if (!el.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
          const b = el.getBoundingClientRect();
          const left = Math.max(0,a.left,b.left), top = Math.max(0,a.top,b.top);
          const right = Math.min(innerWidth,a.right,b.right), bottom = Math.min(innerHeight,a.bottom,b.bottom);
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
