window.TransformerLabs.register('scale', root => {
  const scores = [3, 2, 1];
  root.innerHTML = `
    <div class="tl-controls sc-controls">
      <label>缩放倍数 <span class="tl-num"></span>
        <input type="range" min="1" max="10" step="0.1" value="1" aria-label="缩放倍数">
      </label>
      ${[1, 2, 10].map(k => `<button type="button" value="${k}">${k}×</button>`).join('')}
    </div>
    <div class="sc-bars tl-num">
      <div class="sc-row tl-note"><span>得分</span><span>Softmax 概率</span><span>p</span></div>
      ${scores.map(() => `
        <div class="sc-row"><span></span><div class="sc-track"><div></div></div><span></span></div>
      `).join('')}
      <div class="sc-row sc-slope">
        <span>导数</span><div class="sc-track"><div></div></div><span></span>
      </div>
    </div>
    <div class="tl-note">概率条满格为 1。绿色条表示最大项概率对自身得分的导数 p₁(1 − p₁)，满格为 0.25。</div>
    <div class="tl-result" aria-live="polite"></div>`;

  const slider = root.querySelector('input');
  const presets = root.querySelectorAll('button');
  const tracks = root.querySelectorAll('.sc-track');
  function render() {
    const k = Number(slider.value);
    root.querySelector('label span').textContent = k.toFixed(1) + '×';
    presets.forEach(button => button.setAttribute('aria-pressed', Number(button.value) === k));
    const weights = scores.map(x => Math.exp((x - scores[0]) * k));
    const sum = weights.reduce((a, b) => a + b);
    const p = 1 / sum;
    const derivative = p * (1 - p);
    tracks.forEach((track, i) => {
      const slope = i === scores.length;
      const value = slope ? derivative : weights[i] / sum;
      if (!slope) track.previousElementSibling.textContent = Number((scores[i] * k).toFixed(1));
      track.firstElementChild.style.width = (slope ? 400 : 100) * value + '%';
      track.nextElementSibling.textContent = value < 0.000005 ? value.toExponential(1) : value.toFixed(5);
    });
    root.querySelector('.tl-result').textContent =
      `相邻得分相差 ${k}，第一项占 ${(100 * p).toFixed(3)}%。` +
      (p > 0.99 ? '输出接近 One-Hot，第一项的导数接近 0。' : '继续放大得分差距，第一项的导数会变小。');
  }
  slider.addEventListener('input', render);
  presets.forEach(button => button.addEventListener('click', () => {
    slider.value = button.value;
    render();
  }));
  render();
});

window.TransformerLabs.register('quadratic', root => {
  const lengths = [1, 2, 4, 8, 16, 32, 64];
  const ticks = [0, 16, 32, 48, 64];
  const format = n => n.toLocaleString('en-US');
  function memory(k, heads) {
    const bytes = (k * 1024) ** 2 * heads * 2;
    return bytes >= 2 ** 30 ? bytes / 2 ** 30 + ' GiB' : bytes / 2 ** 20 + ' MiB';
  }
  root.innerHTML = `
    <div class="tl-controls">
      <label>注意力头数 <select>
        ${[1, 2, 4, 8, 16, 32, 64].map(h => `<option>${h}</option>`).join('')}
      </select></label>
      <span class="tl-note">1K = 1,024 个 Token</span>
    </div>
    <div class="sc-compare">
      <div class="sc-plot" aria-hidden="true">
        <div class="sc-area"></div>
        ${ticks.map(t => `
          <span class="sc-x" style="left:${100 * t / 64}%">${t ? t + 'K' : '0'}</span>
          ${t ? `<span class="sc-y" style="bottom:${100 * t / 64}%">${t}K</span>` : ''}
        `).join('')}
      </div>
      <div class="sc-list">
        <div class="tl-note"><span>序列长度</span><span>理论显存</span></div>
        ${lengths.map(k => `<button type="button" value="${k}" class="tl-num"><span>${k}K</span><span></span></button>`).join('')}
      </div>
    </div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">方形表示单头矩阵。仅计单样本、单层，每头显式存一张完整 FP16 矩阵，每元素 2 字节。FlashAttention 可避免完整存储，实际显存占用会不同。</div>`;

  const select = root.querySelector('select');
  const buttons = root.querySelectorAll('button');
  let k = 16;
  function render() {
    const heads = Number(select.value);
    const n = k * 1024;
    root.querySelector('.sc-area').style.width = 100 * k / 64 + '%';
    buttons.forEach(button => {
      const length = Number(button.value);
      button.setAttribute('aria-pressed', length === k);
      button.lastElementChild.textContent = memory(length, heads);
    });
    root.querySelector('.tl-result').textContent =
      `每头 ${format(n)} × ${format(n)} = ${format(n ** 2)} 个元素，` +
      `面积是 1K 时的 ${format(k ** 2)} 倍。${heads} 个头合计 ${memory(k, heads)}。`;
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    k = Number(button.value);
    render();
  }));
  select.addEventListener('change', render);
  render();
});
