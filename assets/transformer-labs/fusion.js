window.TransformerLabs.register('rrf', root => {
  // 文档、BM25 名次、向量名次。null 表示该路未召回。
  const docs = [['D1', 1, 2], ['D2', 2, null], ['D3', 3, 1], ['D4', null, 3]];
  root.innerHTML = `
    <div class="tl-controls">
      <button type="button">标准等权</button>
      <button type="button">加权</button>
    </div>
    <div class="fu-sliders">
      <label><span>平滑常数 k</span><span class="tl-num"></span>
        <input type="range" min="0" max="100" value="60" aria-label="平滑常数 k"></label>
      <label><span class="fu-key fu-bm">BM25 权重</span><span class="tl-num"></span>
        <input type="range" min="0" max="3" step="0.1" value="1" aria-label="BM25 权重"></label>
      <label><span class="fu-key fu-dense">向量权重</span><span class="tl-num"></span>
        <input type="range" min="0" max="3" step="0.1" value="1" aria-label="向量权重"></label>
    </div>
    <div class="tl-note">每路贡献 = 权重 ÷（k + 名次）。条长以本轮最高融合分为基准。</div>
    <div class="fu-ranking" aria-live="polite"></div>`;

  const [equal, weighted] = root.querySelectorAll('button');
  const inputs = root.querySelectorAll('input');
  const [smooth, bm, dense] = inputs;
  const ranking = root.querySelector('.fu-ranking');
  const detail = (rank, value) => rank ? `第${rank}名 · ${value.toFixed(6)}` : '缺席 · 0';

  function render() {
    const k = smooth.valueAsNumber;
    for (const input of inputs) {
      input.previousElementSibling.textContent = input.valueAsNumber.toFixed(input === smooth ? 0 : 1);
    }
    const rows = docs.map(([doc, a, b]) => {
      const left = a ? bm.valueAsNumber / (k + a) : 0;
      const right = b ? dense.valueAsNumber / (k + b) : 0;
      return { doc, a, b, left, right, score: left + right };
    }).sort((x, y) => y.score - x.score);
    const scale = 100 / (rows[0].score || 1);
    let rank = 1;
    ranking.innerHTML = rows.map(({ doc, a, b, left, right, score }, i) => {
      if (i && Math.abs(rows[i - 1].score - score) > 1e-12) rank = i + 1;
      return `<div class="fu-row">
        <div class="fu-title"><span>第 ${rank} 名　<strong>${doc}</strong></span>
          <span class="tl-num">${score.toFixed(6)}</span></div>
        <div class="fu-stack" aria-hidden="true">
          <span class="fu-bm" style="width:${left * scale}%"></span>
          <span class="fu-dense" style="width:${right * scale}%"></span>
        </div>
        <div class="fu-detail tl-note">
          <span class="fu-key fu-bm">BM25 ${detail(a, left)}</span>
          <span class="fu-key fu-dense">向量 ${detail(b, right)}</span>
        </div>
      </div>`;
    }).join('');
  }

  function mode(custom) {
    equal.setAttribute('aria-pressed', String(!custom));
    weighted.setAttribute('aria-pressed', String(custom));
    bm.disabled = dense.disabled = !custom;
    bm.value = '1';
    dense.value = custom ? '2' : '1';
    render();
  }
  equal.addEventListener('click', () => mode(false));
  weighted.addEventListener('click', () => { if (dense.disabled) mode(true); });
  for (const input of inputs) input.addEventListener('input', render);
  mode(false);
});

window.TransformerLabs.register('bce', root => {
  let z = Math.log(1 / 3); // sigmoid(z) = 0.25
  let y = 1;
  let steps = 0;
  const sigmoid = x => 1 / (1 + Math.exp(-x));
  const loss = p => y ? -Math.log(p) : -Math.log1p(-p);
  const fmt = x => x.toFixed(4);
  root.innerHTML = `
    <div class="tl-controls">
      <span>真实标签 y</span>
      <button type="button">相关 1</button>
      <button type="button">不相关 0</button>
    </div>
    <div class="fu-preview" aria-live="polite"></div>
    <div class="tl-controls">
      <button type="button">更新一步</button>
      <span class="tl-note"></span>
    </div>
    <div class="fu-assume tl-note">单样本演示，固定其他参数，只更新输出层偏置。学习率为 1，因此 logit z 的变化量等于负梯度。</div>`;
  const [positive, negative, update] = root.querySelectorAll('button');
  const preview = root.querySelector('.fu-preview');
  function render() {
    positive.setAttribute('aria-pressed', String(y === 1));
    negative.setAttribute('aria-pressed', String(y === 0));
    const p = sigmoid(z);
    const gradient = p - y;
    const next = sigmoid(z - gradient);
    preview.innerHTML = `
      <div class="fu-title"><strong>相关概率 p = sigmoid(z)</strong>
        <span class="tl-num">${fmt(p)} → ${fmt(next)}</span></div>
      <div class="fu-axis" aria-hidden="true">
        <span class="fu-shift" style="left:${Math.min(p, next) * 100}%;width:${Math.abs(next - p) * 100}%"></span>
        <span class="fu-now" style="left:${p * 100}%"></span>
        <span class="fu-next" style="left:${next * 100}%"></span>
      </div>
      <div class="fu-title tl-note"><span>${y ? '0' : '0 目标'}</span><span>0.5</span><span>${y ? '目标 1' : '1'}</span></div>
      <div class="fu-legend tl-note"><span>○ 当前</span><span>● 下一步</span></div>
      <div class="tl-result">
        <div>梯度 p − y = <span class="tl-num">${fmt(gradient)}</span>，${y ? '调高' : '调低'}分数</div>
        <div class="fu-title"><span>logit z</span><span class="tl-num">${fmt(z)} → ${fmt(z - gradient)}</span></div>
        <div class="fu-title"><strong>BCE 损失</strong><span class="tl-num">${fmt(loss(p))} → ${fmt(loss(next))}</span></div>
      </div>`;
    update.nextElementSibling.textContent = `已更新 ${steps} 步`;
  }
  positive.addEventListener('click', () => { y = 1; render(); });
  negative.addEventListener('click', () => { y = 0; render(); });
  update.addEventListener('click', () => {
    z -= sigmoid(z) - y;
    steps++;
    render();
  });
  render();
});
