window.TransformerLabs.register('lora', root => {
  const ranks = [4, 8, 16, 32, 64];
  const d = 4096;
  root.innerHTML = `
    <label class="tl-controls tf-rank">
      <span>秩 r = <span class="tl-num"></span></span>
      <input type="range" min="0" max="4" value="2" aria-label="LoRA 秩 r">
      <span>固定 α = 32</span>
    </label>
    <div class="tf-product">
      <div>B · 训练<div class="tf-frame"><div class="tf-b"></div></div>
        <span class="tl-num">4096×<span data-r></span></span></div>
      <span>×</span>
      <div>A · 训练<div class="tf-frame"><div class="tf-a"></div></div>
        <span class="tl-num"><span data-r></span>×4096</span></div>
      <span>=</span>
      <div>BA · 乘积<div class="tf-frame"><div class="tf-ba"></div></div>
        <span class="tl-num">4096×4096</span></div>
    </div>
    <div class="tl-note">虚线框表示原权重的尺寸。A 的行数与 B 的列数均为 r，图中将这条短边放大 32 倍。</div>
    <div class="tl-result" aria-live="polite"></div>`;

  const slider = root.querySelector('input');
  const product = root.querySelector('.tf-product');
  function update() {
    const r = ranks[slider.valueAsNumber];
    const params = 2 * d * r;
    const ratio = params / (d * d);
    slider.setAttribute('aria-valuetext', String(r));
    root.querySelector('.tf-rank .tl-num').textContent = r;
    product.querySelectorAll('[data-r]').forEach(el => el.textContent = r);
    product.style.setProperty('--tf-short', `${100 * 32 * r / d}%`);
    root.querySelector('.tl-result').innerHTML = `
      <div>只训练 A、B，共 <span class="tl-num">${params.toLocaleString('en-US')}</span> 个参数，
        占原权重的 <span class="tl-num">${(ratio * 100).toFixed(3)}%</span>（1/${1 / ratio}）。</div>
      <div>缩放系数 α/r = 32/${r} = ${32 / r}，有效权重 W = W₀ + ${32 / r} × BA。</div>
      <div class="tl-note">单个线性层，忽略偏置。W₀ 的 16,777,216 个参数仍保留并冻结。BA 的秩最多为 ${r}。</div>`;
  }
  slider.addEventListener('input', update);
  update();
});

window.TransformerLabs.register('encoder', root => {
  const rows = [['TCP', '为什么', '需要', '三次握手？'], ['TCP', '三次握手', '的', '原理']];
  const names = ['查询', '候选文档'];
  root.innerHTML = `
    <div class="tl-controls">
      <button type="button">Bi-Encoder</button>
      <button type="button">Cross-Encoder</button>
    </div>
    <div class="tf-net">
      ${rows.map((row, i) => `
        <div class="tf-row">
          <span class="tf-label">${names[i]}</span>
          ${row.map(word => `<button type="button" aria-label="${names[i]}中的${word}">${word}</button>`).join('')}
        </div>`).join('')}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"></svg>
    </div>
    <div class="tl-note">
      <span class="tf-key">段内</span> <span class="tf-key tf-cross">跨文本</span>
      点选词组查看它的连接，再点恢复全部。
      <div>按词组示意双向自注意力，省略自身连线和特殊标记。线条表示可建立的连接，不代表注意力权重。</div>
    </div>
    <div class="tl-result" aria-live="polite"></div>`;

  const modes = root.querySelectorAll('.tl-controls button');
  const tokens = root.querySelectorAll('.tf-row button');
  const svg = root.querySelector('svg');
  let joint = false;
  let focus = -1;

  // Each pair shares one line for both directions. Row centers are at 25% and 75%.
  function draw() {
    const lines = [];
    const x = i => (i % 4 + 0.5) * 25;
    tokens.forEach((button, i) => {
      button.setAttribute('aria-pressed', String(i === focus));
      const top = i < 4;
      const y = top ? 25 : 75;
      for (let j = i + 1; j < tokens.length; j++) {
        if (focus !== -1 && i !== focus && j !== focus) continue;
        const across = top && j >= 4;
        if (across && !joint) continue;
        const bend = (top ? -1 : 1) * (19 + 9 * (j - i));
        const path = across ? `L${x(j)} 75` : `Q${(x(i) + x(j)) / 2} ${y + bend} ${x(j)} ${y}`;
        lines.push(`<path class="${across ? 'tf-cross' : ''}" d="M${x(i)} ${y} ${path}"/>`);
      }
    });
    svg.innerHTML = lines.join('');
    modes.forEach((button, i) => button.setAttribute('aria-pressed', String(Boolean(i) === joint)));
    const scope = focus < 0 ? '全部词组' : `${names[Math.floor(focus / 4)]}「${tokens[focus].textContent}」`;
    root.querySelector('.tl-result').innerHTML = `
      <div>${scope} · 跨文本连接 ${joint ? (focus < 0 ? 16 : 4) : 0} 对</div>
      ${joint ? `
        <div>拼接查询和文档 → [CLS] 隐藏向量 → 线性层 → 相关性得分</div>
        <div class="tl-note">文档表示依赖查询。每个候选都要与查询联合编码，无法提前算出未知查询的得分。</div>`
      : `
        <div>分别编码 → 查询向量、文档向量 → 余弦相似度</div>
        <div class="tl-note">文档向量可以提前计算并建索引。新查询只需编码一次，再与文档向量比较。</div>`}`;
  }
  modes.forEach((button, i) => button.addEventListener('click', () => {
    joint = Boolean(i);
    draw();
  }));
  tokens.forEach((button, i) => button.addEventListener('click', () => {
    focus = focus === i ? -1 : i;
    draw();
  }));
  draw();
});
