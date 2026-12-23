// Offline browser harness, injected once per turn. No values, identifiers or network I/O.
({index, expected}) => {
  const result = window.coachPaint = {};
  const messages = document.getElementById("messages");
  const field = document.getElementById("messageInput");
  const button = document.getElementById("send");
  function visible(bubble, first) {
    if (!bubble || document.hidden || !bubble.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false;
    const area = messages.getBoundingClientRect();
    const walker = document.createTreeWalker(bubble, NodeFilter.SHOW_TEXT);
    for (let node; (node = walker.nextNode()); ) {
      if (node.parentElement.closest('button,[hidden],[aria-hidden="true"]')) continue;
      // For the fixed local producer, locate its known first letter independently
      // of the UI's Markdown handling. Never copy the prefix to the result.
      const match = first ? {index:node.data.indexOf(first), 0:first} :
        /[^\s\p{Cf}\p{Cc}#>*_~\x60|]/u.exec(node.data);
      if (!match || match.index < 0) continue;
      const range = new Range();
      range.setStart(node, match.index);
      range.setEnd(node, match.index + match[0].length);
      const box = range.getBoundingClientRect();
      const x = box.x + box.width / 2, y = box.y + box.height / 2;
      if (box.height && box.width && x > area.left && x < area.right && y > area.top && y < area.bottom &&
          node.parentElement.contains(document.elementFromPoint(x,y))) return true;
    }
    return false;
  }
  function begin(event) {
    if (event.type === "keydown" && (event.key !== "Enter" || event.shiftKey || event.isComposing)) return;
    field.removeEventListener("keydown", begin, true);
    button.removeEventListener("click", begin, true);
    const start = event.timeStamp;
    const ms = () => Math.round(performance.now() - start);
    result.action = event.type;
    document.getElementById("composer").addEventListener("submit", () => {
      result.submit = ms();
    }, {once:true, capture:true});
    function sample() {
      if (window.coachPaint !== result) return;
      const user = messages.querySelectorAll(".message.user .bubble")[index];
      const bot = messages.querySelectorAll(".message.assistant .bubble")[index];
      if (result.echo == null && visible(user)) result.echo = ms();
      if (expected && result.visible == null && bot?.textContent.trim() === "**") result.openerOnly = true;
      if (visible(bot, expected)) {
        if (result.visible == null) {
          result.visible = ms();
          result.streaming = bot.classList.contains("streaming");
        }
        if (!bot.classList.contains("streaming") && document.querySelector("#status").dataset.phase === "ready") {
          result.final = ms();
          return;
        }
      }
      if (ms() < 125000) requestAnimationFrame(sample);
    }
    requestAnimationFrame(sample);
  }
  field.addEventListener("keydown", begin, true);
  button.addEventListener("click", begin, true);
}
