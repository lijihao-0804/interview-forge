window.TransformerLabs.register('ffn', root => {
  root.innerHTML = `
    <div class="blk-inputs">
      ${['A', 'B'].map((name, i) => `
        <label class="blk-slider">${name}
          <input type="range" min="-4" max="4" value="${i ? -2 : 1}" aria-label="特征 ${name}">
          <span class="tl-num"></span>
        </label>`).join('')}
    </div>
    <div class="blk-net"></div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">只看一个 Token，忽略偏置。示例投影把前两个激活值相加，后两个相减。靛蓝线表示非零贡献，虚线表示值为 0。</div>`;

  const inputs = root.querySelectorAll('input');
  const values = root.querySelectorAll('.tl-num');
  const names = ['A+B', 'A−B', '2A+B', '−A+2B'];
  const wire = (from, to, value) =>
    `<path class="${value ? 'blk-on' : 'blk-zero'}" d="M${from} 0 C${from} 20 ${to} 20 ${to} 40" vector-effect="non-scaling-stroke"/>`;
  const links = paths => `<svg class="blk-links" viewBox="0 0 400 40"
    preserveAspectRatio="none" aria-hidden="true">${paths.join('')}</svg>`;

  function render() {
    const [a, b] = Array.from(inputs, input => input.valueAsNumber);
    values[0].textContent = a;
    values[1].textContent = b;
    const raw = [a + b, a - b, 2 * a + b, -a + 2 * b];
    const h = raw.map(x => Math.max(0, x));
    const y = [h[0] + h[1], h[2] - h[3]];
    root.querySelector('.blk-net').innerHTML = `
      ${links(raw.map((_, i) => wire(100, 50 + i * 100, a) + wire(300, 50 + i * 100, b)))}
      <div class="blk-row">
        ${raw.map((x, i) => `<div>${names[i]}<div class="tl-num">${x}</div></div>`).join('')}
      </div>
      <div class="blk-stage">↓ ReLU · 负数变为 0，正数保留</div>
      <div class="blk-row">
        ${h.map(x => `<div class="tl-num ${x ? 'blk-on' : 'blk-zero'}">${x}</div>`).join('')}
      </div>
      ${links(h.map((x, i) => wire(50 + i * 100, i < 2 ? 100 : 300, x)))}
      <div class="blk-row tl-num">
        <div>${h[0]} + ${h[1]} = ${y[0]}</div>
        <div>${h[2]} − ${h[3]} = ${y[1]}</div>
      </div>`;
    root.querySelector('.tl-result').textContent =
      `4 个组合中有 ${h.filter(x => x > 0).length} 个大于 0。投影回二维后，输出为 [${y.join(', ')}]。`;
  }
  inputs.forEach(input => input.addEventListener('input', render));
  render();
});

window.TransformerLabs.register('residual', root => {
  root.innerHTML = `
    <div class="tl-controls">
      <button type="button" aria-label="残差旁路" aria-pressed="true">残差旁路</button>
      <label class="blk-slider">F′(x)
        <input type="range" min="-1.5" max="1.5" step="0.1" value="0.1" aria-label="每层变换的导数">
        <span class="tl-num"></span>
      </label>
      <label class="blk-slider">层数
        <input type="range" min="1" max="100" value="8" aria-label="网络层数">
        <span class="tl-num"></span>
      </label>
    </div>
    <div class="tl-note">标量示例。假设各层 F′(x) 相同，输出端梯度为 1。橙色箭头从右向左表示梯度反传，绿色表示残差旁路。</div>
    <div class="blk-path"></div>
    <div class="tl-result" aria-live="polite"></div>`;
  const toggle = root.querySelector('button');
  const [derivative, depth] = root.querySelectorAll('input');
  const [dLabel, nLabel] = root.querySelectorAll('.tl-num');
  let bypass = true;
  const format = x => x !== 0 && (Math.abs(x) < 0.001 || Math.abs(x) >= 10000)
    ? x.toExponential(2) : String(+x.toPrecision(4));

  function render() {
    const d = derivative.valueAsNumber;
    const n = depth.valueAsNumber;
    const factor = +(Number(bypass) + d).toFixed(1);
    const magnitude = Math.abs(factor);
    const gradient = factor ** n;
    dLabel.textContent = d.toFixed(1);
    nLabel.textContent = n;
    toggle.setAttribute('aria-pressed', String(bypass));
    toggle.textContent = bypass ? '残差旁路已开' : '残差旁路已关';

    // 横轴按反传方向排列，纵轴从零到本次曲线的最大值。
    const peak = Math.max(1, Math.abs(gradient));
    const points = Array.from({ length: n + 1 }, (_, i) =>
      `${300 - 300 * i / n},${80 - 76 * magnitude ** i / peak}`);
    root.querySelector('.blk-path').innerHTML = `
      <svg class="blk-layer" viewBox="0 0 300 104" aria-hidden="true">
        <text x="24" y="66">输入</text><text x="276" y="66">输出</text>
        <g class="blk-grad">
          <path d="M254 61H196 M104 61H46 M54 55L46 61L54 67 M204 55L196 61L204 67"/>
          <rect x="104" y="44" width="92" height="34" rx="8"/>
        </g>
        <text x="150" y="66">F′ = ${d}</text>
        ${bypass ? `<path class="blk-skip" d="M234 61V20H188 M112 20H66V61 M60 53L66 61L72 53"/>
          <text x="150" y="25">旁路 ×1</text>` : ''}
        <text x="150" y="99">每层乘以 ${bypass ? `1 + (${d}) = ` : ''}${factor}</text>
      </svg>
      <div class="blk-ends"><span>反传 ${n} 层</span><span>梯度绝对值</span><span>起点</span></div>
      <div class="blk-scale">纵轴 0 到 ${format(peak)}</div>
      <svg class="blk-plot" viewBox="0 0 300 84" preserveAspectRatio="none" aria-hidden="true">
        <path stroke="var(--line)" d="M0 80H300"/>
        <polyline class="blk-grad" points="${points.join(' ')}" vector-effect="non-scaling-stroke"/>
      </svg>
      <div class="blk-ends tl-num"><span>${format(Math.abs(gradient))}</span><span>1</span></div>`;
    const trend = magnitude === 0 ? '梯度在第一步就变为 0'
      : magnitude === 1 ? '梯度绝对值不变'
      : magnitude < 1 ? '梯度绝对值逐层缩小' : '梯度绝对值逐层放大';
    root.querySelector('.tl-result').innerHTML =
      `输入端梯度 <span class="tl-num">(${factor})<sup>${n}</sup> ≈ ${format(gradient)}</span>。
       ${trend}${factor < 0 ? '，符号逐层翻转' : ''}。`;
  }
  toggle.addEventListener('click', () => {
    bypass = !bypass;
    render();
  });
  derivative.addEventListener('input', render);
  depth.addEventListener('input', render);
  render();
});
