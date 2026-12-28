(() => {
  for (const group of document.querySelectorAll(".if-guide [role=group]")) {
    const buttons = [...group.querySelectorAll("button[aria-controls]")];
    function activate(selected) {
      for (const b of buttons) {
        b.setAttribute("aria-pressed",String(b===selected));
        document.getElementById(b.getAttribute("aria-controls")).hidden=b!==selected;
      }
    }
    buttons.forEach((b,i) => {
      b.addEventListener("click",()=>activate(b));
      b.addEventListener("keydown",e=>{
        if (!["ArrowLeft","ArrowRight"].includes(e.key)) return;
        e.preventDefault();
        const next=buttons[(i+(e.key==="ArrowLeft"?-1:1)+buttons.length)%buttons.length];
        activate(next);
        next.focus();
      });
    });
  }
})();
