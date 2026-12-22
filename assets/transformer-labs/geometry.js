window.TransformerLabs.register('rope', root => {
  const ticks = Array.from({ length: 12 }, (_, i) =>
    `<path transform="rotate(${i * 30})" d="M96 0H103"/>`).join('');
  root.innerHTML = `
    <div class="geo-rotor">
      <svg viewBox="-130 -130 260 260" aria-hidden="true">
        <g stroke="var(--line)" fill="none">
          <circle r="96"/><circle r="48" stroke-dasharray="2 4"/>
          <path d="M-109 0H109 M0 -109V109"/>${ticks}
        </g>
        <g class="geo-frame">
          <path class="geo-sector" fill="var(--brand-soft)"/>
          <path class="geo-arc" stroke="var(--text)" stroke-width="1.6" fill="none"/>
          <path class="geo-drop" stroke="var(--muted)" stroke-dasharray="4 3" fill="none"/>
          <path class="geo-q" d="M0 -2H82V-6L96 0 82 6V2H0Z"/>
          <path class="geo-k" d="M0 -2H82V-6L96 0 82 6V2H0Z"/>
          <circle class="geo-foot" r="4" stroke="var(--panel)" stroke-width="1.5" fill="var(--text)"/>
        </g>
        <g text-anchor="middle" dy="0">
          <text class="geo-q" dy="5">Q</text><text class="geo-k" dy="5">K</text>
          <text class="geo-angle" dy="4"></text>
        </g>
      </svg>
      <div class="geo-settings">
        <div class="tl-note">假设 Q、K 初始均为 [1, 0]，每个位置逆时针旋转 30°。</div>
        <div class="geo-legend tl-num"><span class="geo-q"></span><span class="geo-k"></span></div>
        <label>同步平移 <span class="tl-num"></span>
          <input type="range" min="0" max="11" value="1" aria-label="同步平移，调整 Q 的位置 m">
        </label>
        <label>位置间距 <span class="tl-num"></span>
          <input type="range" min="0" max="6" value="1" aria-label="位置间距 n 减 m">
        </label>
        <div class="tl-result" aria-live="polite"></div>
        <div class="tl-note">圆点是 K 在 Q 轴上的投影。同步平移时，相对角和点积保持不变。</div>
      </div>
    </div>`;

  const get = selector => root.querySelector(selector);
  const [position, gap] = root.querySelectorAll('input');
  const [mLabel, gapLabel] = root.querySelectorAll('label span');
  const radians = Math.PI / 180;
  function point(radius, degrees) {
    const a = degrees * radians;
    return [radius * Math.cos(a), -radius * Math.sin(a)];
  }
  function place(selector, radius, degrees, text) {
    const node = get(selector);
    const [x, y] = point(radius, degrees);
    node.setAttribute('x', x);
    node.setAttribute('y', y);
    node.textContent = text;
  }
  function draw() {
    const m = +position.value;
    const d = +gap.value;
    const a = m * 30;
    const delta = d * 30;
    const dot = Math.cos(delta * radians);
    const arc = d ? `M40 0 A40 40 0 0 0 ${point(40, delta)}` : '';
    get('.geo-frame').setAttribute('transform', `rotate(${-a})`);
    get('path.geo-k').setAttribute('transform', `rotate(${-delta})`);
    get('path.geo-q').setAttribute('stroke', d ? 'none' : 'var(--brand)');
    get('.geo-arc').setAttribute('d', arc);
    get('.geo-sector').setAttribute('d', d ? arc + ' L0 0Z' : '');
    get('.geo-drop').setAttribute('d', `M${point(96, delta)} V0`);
    get('.geo-foot').setAttribute('cx', 96 * dot);
    place('text.geo-q', 115, a - (d ? 0 : 6), 'Q');
    place('text.geo-k', 115, a + delta + (d ? 0 : 6), 'K');
    place('.geo-angle', 62, a + delta / 2, d ? delta + '°' : '');
    mLabel.textContent = 'm = ' + m;
    gapLabel.textContent = 'n − m = ' + d;
    get('span.geo-q').textContent = `Q · 位置 ${m} · ${a}°`;
    get('span.geo-k').textContent = `K · 位置 ${m + d} · ${a + delta}°`;
    get('.tl-result').textContent = `点积 = cos(${delta}°) ≈ ${dot.toFixed(3)}`;
  }
  position.addEventListener('input', draw);
  gap.addEventListener('input', draw);
  draw();
});

window.TransformerLabs.register('grpo', root => {
  const wrong = [884, 878, 898, 848, 928];
  const rewards = [1, 0, 0, 1, 0];
  root.innerHTML = `
    <div class="geo-group">
      <div>37 × 24 = ?　<span class="tl-note">示例回答，答对得 1，答错得 0。</span></div>
      <div class="geo-row tl-note">
        <span>回答</span><span>奖励</span>
        <span class="geo-scale"><span>−2</span>0<span>+2</span></span><span>优势</span>
      </div>
      ${rewards.map(() => `<div class="geo-row tl-num">
        <button type="button"></button><span></span>
        <div class="geo-track" aria-hidden="true"><div></div></div>
        <span></span>
      </div>`).join('')}
      <div class="tl-result" aria-live="polite"></div>
      <div class="tl-note">优势 = (奖励 − 组内均值) / (总体标准差 + ε)，此处 ε = 10⁻⁸。</div>
    </div>`;
  const rows = root.querySelectorAll('.geo-row.tl-num');
  function draw() {
    const count = rewards.reduce((sum, r) => sum + r, 0);
    const mean = count / rewards.length;
    // 二值奖励的总体方差为 p(1 − p)。
    const sigma = Math.sqrt(mean * (1 - mean));
    rows.forEach((row, i) => {
      const [button, reward, track, value] = row.children;
      const r = rewards[i];
      const advantage = (r - mean) / (sigma + 1e-8);
      button.textContent = r ? '✓ 888' : '× ' + wrong[i];
      button.setAttribute('aria-label', `回答 ${i + 1}：${button.textContent}，切换对错`);
      button.setAttribute('aria-pressed', String(Boolean(r)));
      reward.textContent = r;
      const bar = track.firstElementChild;
      bar.style.width = Math.abs(advantage) * 25 + '%';
      bar.style.left = 50 + Math.min(0, advantage) * 25 + '%';
      bar.style.background = r ? 'var(--success)' : 'var(--warning)';
      value.textContent = (advantage > 0 ? '+' : '') + advantage.toFixed(3);
    });
    const message = sigma ? '左负右正，离零越远，与平均水平相差越大。'
      : `全部答${count ? '对' : '错'}，奖励相同，五个优势均为 0。`;
    root.querySelector('.tl-result').textContent =
      `组内均值 ${mean.toFixed(2)}　总体标准差 ${sigma.toFixed(3)}。${message}`;
  }
  rows.forEach((row, i) => row.firstElementChild.addEventListener('click', () => {
    rewards[i] = 1 - rewards[i];
    draw();
  }));
  draw();
});
