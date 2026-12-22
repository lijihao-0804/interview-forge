// An explicit question freezes one public selection until the next send.
// Never serialize this draft to storage or read content from a chat bubble.
(function () {
  "use strict";
  function summary(block, point, label) {
    const i = point.frame, nth = "第 "+(i+1);
    if (block.type === "animation")
      return point.cue ? [label+" · "+nth+" 步", "所选时刻的说明 · "+point.cue] : [label,"仅问题目，不附播放位置"];
    if (block.type === "example") {
      const sample = point.sample || block;
      if (!Object.hasOwn(sample,"input")) return [label,"仅问原示例主题，不附预设或位置"];
      const data = (point.sample ? "将发送我的输入 " : "原示例 ")+JSON.stringify(sample.input);
      return [label+" · "+nth+" 步",data+(sample.kind === "binary_search" ? " · 目标 "+sample.target : "")];
    }
    if (block.type === "table") return [block.title+" · "+nth+" 行",
      block.columns.map((c,j) => c+" "+block.rows[i][j]).join("，")];
    if (block.type === "bars") return [block.title+" · "+nth+" 项",block.labels[i]+" · "+block.values[i]];
    if (block.type === "sequence") return [block.title+" · "+nth+" 项",block.items[i]];
    if (block.type === "trace") return [block.title+" · "+nth+" 步",block.frames[i].caption];
    if (block.type === "graph") {
      const step = block.steps[i];
      return [block.title+" · "+nth+" 步","定型 "+block.nodes[step.node]+"，距离 "+step.distances[step.node]];
    }
  }
  function attach(input, ready) {
    const preview = document.getElementById("coachQuestion");
    if (!preview) return null;
    const title = document.getElementById("coachQuestionTitle");
    const detail = document.getElementById("coachQuestionDetail");
    let selected = null, pending = null, placeholder = input.placeholder;
    function clear(owner) {
      if (owner && pending?.owner !== owner && selected?.owner !== owner) return;
      const old = pending;
      pending = selected = null;
      old?.cancel?.();
      title.textContent = detail.textContent = "";
      preview.hidden = true;
      if (input.placeholder === "想问这一步的什么？确认后发送…") input.placeholder = placeholder;
    }
    document.getElementById("removeQuestion").onclick = () => {
      clear();
      input.dispatchEvent(new Event("input"));
      input.focus();
    };
    function peek() {
      if (selected && (!selected.active() || preview.hidden)) clear();
      return selected?.event;
    }
    function bind(slot, active, id, index, block, player, label) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "coach-ask";
      button.textContent = block.type === "animation" ? "问题目" : "问这步";
      if (block.type === "animation" || block.type === "example") player.askButton = button;
      button.title = "把当前选择附到输入框，确认发送后才提问";
      button.onclick = async () => {
        if (!active() || !ready()) return;
        clear();
        player.pause?.();
        const request = pending = {owner:player, cancel:player.cancelSelection};
        const point = await player.selection();
        if (pending !== request) return;
        pending = null;
        if (!point || !active() || !ready()) return;
        const [heading,content] = summary(block,point,label);
        selected = {owner:player, active, event:{message_id:id, block:index, ...point}};
        title.textContent = "本次附上 · "+heading;
        detail.textContent = content;
        preview.hidden = false;
        input.dispatchEvent(new Event("input"));
        placeholder = input.placeholder;
        input.placeholder = "想问这一步的什么？确认后发送…";
        input.focus();
      };
      slot.append(button);
      return () => {
        clear(player);
        if (player.askButton === button) player.askButton = null;
        button.onclick = null;
        button.remove();
      };
    }
    return {bind,peek,clear,waiting:()=>!!pending};
  }
  window.ForgeCoachQuestion = Object.freeze({attach});
})();
