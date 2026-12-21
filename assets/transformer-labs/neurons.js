window.TransformerLabs.register('activation', root => {
  const curves = [
    { name: 'ReLU', max: 6, f: x => Math.max(0, x),
      slope: x => x === 0 ? null : Number(x > 0) },
    { name: 'Sigmoid', max: 1, f: x => 1 / (1 + Math.exp(-x)),
      slope: (x, y) => y * (1 - y) }
  ];
  const px = x => 150 + 22 * x;
  root.innerHTML = `
    <label class="neu-slider">输入 x <span class="tl-num"></span>
      <input type="range" min="-6" max="6" step="0.1" value="-2" aria-label="输入 x">
    </label>
    <div class="neu-plots"></div>
    <div class="tl-note">圆点表示输出，橙色虚线是切线。两图纵轴刻度不同，比较斜率请看数值。</div>`;

  const slider = root.querySelector('input');
  const draw = curves.map(({ name, max, f, slope }) => {
    const py = y => 122 - 104 * y / max;
    const points = Array.from({ length: 241 }, (_, i) => {
      const x = (i - 120) / 20;
      return `${px(x)},${py(f(x))}`;
    });
    const plot = document.createElement('div');
    plot.innerHTML = `
      <div class="neu-name">${name}</div>
      <svg viewBox="0 0 300 148" aria-hidden="true">
        <path d="M18 18H282 M18 70H282 M18 122H282 M150 8V122" stroke="var(--line)"/>
        <g text-anchor="middle" fill="var(--muted)">
          <text x="137" y="14">${max}</text>
          <text x="133" y="65">${max / 2}</text>
          <text x="18" y="140">−6</text><text x="150" y="140">0</text>
          <text x="282" y="140">6</text><text x="294" y="126">x</text>
        </g>
        <polyline points="${points.join(' ')}" fill="none" stroke="var(--brand)" stroke-width="3"/>
        <g class="neu-marker"></g>
      </svg>
      <div class="neu-readout" aria-live="polite"></div>`;
    root.querySelector('.neu-plots').append(plot);
    return x => {
      const y = f(x);
      const m = slope(x, y);
      const tangent = t => `${px(t)},${py(y + m * (t - x))}`;
      const left = Math.max(-6, x - 2, m ? x - (y + max / 12) / m : -6);
      const right = Math.min(6, x + 2);
      plot.querySelector('.neu-marker').innerHTML = `
        <path d="M${px(x)} 122V${py(y)}" stroke="var(--muted)" stroke-dasharray="2 3"/>
        ${m === null ? '' : `<path d="M${tangent(left)}L${tangent(right)}" stroke="var(--warning)"
          stroke-width="2.5" stroke-dasharray="6 3"/>`}
        <circle cx="${px(x)}" cy="${py(y)}" r="5" fill="var(--brand)" stroke="var(--panel)" stroke-width="2"/>`;
      plot.querySelector('.neu-readout').textContent =
        `输出 ${+y.toFixed(4)}　斜率 ${m === null ? '不存在' : +m.toFixed(4)}`;
    };
  });
  function update() {
    root.querySelector('.tl-num').textContent = slider.valueAsNumber.toFixed(1);
    draw.forEach(render => render(slider.valueAsNumber));
  }
  slider.addEventListener('input', update);
  update();
});

window.TransformerLabs.register('memory', root => {
  const inputs = [2, 3, 4, 5];
  const sub = '₀₁₂₃₄';
  const fmt = n => +n.toFixed(3);
  let step = inputs.length;
  root.innerHTML = `
    <div class="tl-note">假设状态是一个数，忽略激活函数。h₀ = 0，每步用同一个递归系数 a。</div>
    <label class="neu-slider">递归系数 a <span class="tl-num"></span>
      <input type="range" min="0" max="1" step="0.1" value="0.5" aria-label="递归系数 a">
    </label>
    <div class="neu-steps" role="group" aria-label="查看计算步骤">
      ${inputs.map((_, i) => `<button type="button">第${i + 1}步</button>`).join('')}
    </div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="neu-bars"></div>
    <div class="tl-note">每多传一步，影响系数就再乘一次 a。贡献 = 输入 × 影响系数。</div>`;
  const slider = root.querySelector('input');
  const buttons = root.querySelectorAll('button');
  function update() {
    const a = slider.valueAsNumber;
    root.querySelector('.tl-num').textContent = a.toFixed(1);
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', i + 1 === step));
    const prev = inputs.slice(0, step - 1).reduce((h, x) => a * h + x, 0);
    const x = inputs[step - 1];
    root.querySelector('.tl-result').textContent =
      `h${sub[step]} = ${a} × ${fmt(prev)} + ${x} = ${fmt(a * prev + x)}`;
    root.querySelector('.neu-bars').innerHTML = `
      <span>输入</span><span>影响系数（0～1）</span><span>对 h${sub[step]} 的贡献</span>` +
      inputs.map((value, i) => {
        const label = `<span>x${sub[i + 1]} = ${value}</span>`;
        if (i >= step) return label + '<span>尚未输入</span><span>—</span>';
        const weight = a ** (step - i - 1);
        return `${label}
          <span class="neu-weight"><span class="neu-track" style="--neu-width:${weight * 100}%"></span>${fmt(weight)}</span>
          <span class="tl-num">${fmt(value * weight)}</span>`;
      }).join('');
  }
  buttons.forEach((button, i) => button.addEventListener('click', () => {
    step = i + 1;
    update();
  }));
  slider.addEventListener('input', update);
  update();
});
