// Each panel owns its steps and renderer. Only the player advances the cursor.
window.LegacyPlayer = function (panel, state, render, schedule) {
  const bar = panel.querySelector('.controls');
  const error = panel.querySelector('.input-err-msg');
  if (error) error.setAttribute('role', 'alert');
  for (const input of panel.querySelectorAll('.custom-input')) {
    const label = input.previousElementSibling;
    if (label?.matches('label')) input.setAttribute('aria-label', label.textContent.trim());
  }
  const play = bar.querySelector('.btn-auto');
  const info = bar.querySelector('.step-info');
  const seek = document.createElement('input');
  seek.type = 'range';
  seek.min = 0;
  seek.setAttribute('aria-label', '跳转到步骤');
  const speed = document.createElement('select');
  speed.className = 'speed-slider';
  speed.setAttribute('aria-label', '播放速度');
  for (const rate of [0.5, 1, 2, 4]) speed.add(new Option(rate + '×', rate));
  speed.value = '1';
  const row = document.createElement('div');
  row.className = 'legacy-progress';
  const status = document.createElement('span');
  status.className = 'legacy-status';
  row.append(status, seek, info);
  bar.prepend(row);
  const transport = document.createElement('div');
  transport.className = 'legacy-transport';
  const buttonFor = key => bar.querySelector('.btn-' + key);
  transport.append(buttonFor('first'), buttonFor('prev'), play, buttonFor('next'), buttonFor('last'), speed);
  row.after(transport);
  const reset = buttonFor('reset');
  if (reset) reset.textContent = '↻ 重置';
  const moves = {
    first: () => 0, prev: () => state.stepIdx - 1,
    next: () => state.stepIdx + 1, last: () => state.steps.length - 1
  };
  for (const [key, label] of Object.entries({first:'⏮ 开头', prev:'◀ 上一步', next:'下一步 ▶', last:'末尾 ⏭'})) {
    const button = bar.querySelector('.btn-' + key);
    button.textContent = label;
    button.onclick = () => jump(moves[key]());
  }

  function sync() {
    const last = moves.last();
    if (last < 0) return;
    const i = state.stepIdx;
    if (i >= last) state.running = false;
    play.disabled = seek.disabled = last <= 0;
    play.textContent = state.running ? 'Ⅱ 暂停' : i && i === last ? '↻ 重播' : '▶ 自动播放';
    play.setAttribute('aria-pressed', String(state.running));
    status.textContent = i === last ? '已完成' : state.running ? '播放中' : i ? '已暂停' : '待播放';
    seek.style.setProperty('--fill', (last > 0 ? 100 * i / last : 0) + '%');
    seek.max = last;
    seek.value = i;
    info.textContent = (i + 1) + ' / ' + state.steps.length;
    seek.setAttribute('aria-valuetext', info.textContent);
    for (const [key, dest] of Object.entries(moves)) {
      bar.querySelector('.btn-' + key).disabled = dest() === i || dest() < 0 || dest() > last;
    }
  }

  function stop() {
    clearTimeout(state.timer);
    state.timer = null;
    state.running = false;
    sync();
  }
  function jump(index) {
    stop();
    state.stepIdx = index;
    render();
  }
  function tick() {
    clearTimeout(state.timer);
    if (!state.running) return;
    const frame = state.steps[state.stepIdx];
    const delay = Math.max(900 / speed.value, frame.duration || 0) + (frame.pause || 0);
    state.timer = schedule(() => {
      state.timer = null;
      state.stepIdx++;
      render();
      tick();
    }, delay);
  }
  play.onclick = () => {
    if (state.running) return stop();
    if (state.stepIdx === moves.last()) jump(0);
    state.running = true;
    sync();
    tick();
  };
  speed.onchange = tick;
  seek.oninput = () => jump(seek.valueAsNumber);
  panel.addEventListener('change', e => {
    if (e.target.matches('select') && e.target !== speed) stop();
  }, true);
  panel.addEventListener('input', e => {
    if (!e.target.matches('.custom-input')) return;
    stop();
    panel.querySelectorAll('.preset-btn').forEach(b => {
      b.classList.remove('active');
      b.setAttribute('aria-pressed', 'false');
    });
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  document.addEventListener('keydown', e => {
    if (!bar.offsetWidth || e.altKey || e.ctrlKey || e.metaKey || e.isComposing ||
        e.target.closest('button,input,select,textarea,[role=button],[contenteditable],a')) return;
    const key = {ArrowLeft:'prev', ArrowRight:'next', ' ':'auto', Home:'first', End:'last'}[e.key];
    if (!key) return;
    e.preventDefault();
    bar.querySelector('.btn-' + key).click();
  });
  state.stop = stop;
  state.render = render;
  state.sync = phase => {
    sync();
    const msg = panel.querySelector('.vis-msg');
    if (msg && phase) {
      msg.setAttribute('aria-live', 'polite');
      msg.dataset.phase = phase;
    }
    const line = panel.querySelector('.highlight-line');
    const code = panel.querySelector('.code-scroll');
    if (line && code && code.clientHeight) {
      const y = line.getBoundingClientRect().top - code.getBoundingClientRect().top;
      if (y < 0 || y + line.offsetHeight > code.clientHeight) code.scrollTop += y - code.clientHeight / 2;
    }
    for (const preset of panel.querySelectorAll('.preset-btn')) {
      preset.setAttribute('aria-pressed', String(preset.classList.contains('active')));
    }
    const results = panel.querySelector('.results-scroll');
    if (results) results.scrollTop = results.scrollHeight;
  };
  return stop;
};
