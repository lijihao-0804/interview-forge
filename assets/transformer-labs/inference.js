window.TransformerLabs.register('cache', root => {
  const tokens = ['我', '喜欢', '吃', '苹果', '。', 'EOS'];
  const prompt = 3;
  let step = 0;

  root.innerHTML = `
    <div class="tl-controls">
      <button type="button">上一步</button>
      <button type="button">下一步</button>
      <span class="inf-phase tl-num"></span>
    </div>
    <div class="inf-key tl-note">
      <span class="inf-new">新算</span><span class="inf-reuse">复用</span>
      <span>每列对应一个输入 Token</span>
    </div>
    <div class="inf-strips"></div>
    <div class="tl-result" role="status"></div>
    <div class="tl-note">假设前缀固定，采用标准因果注意力。按单层需要计算 Q、K、V 投影的 Token 位置数计，关闭缓存时每轮重算完整前缀。复用时仍需读取历史 K、V，位置数不代表总运算量或耗时。</div>`;

  const [back, next] = root.querySelectorAll('button');
  function render() {
    const n = prompt + step;
    const reused = step ? n - 1 : 0;
    const totalOff = (prompt + n) * (step + 1) / 2;
    back.disabled = step === 0;
    next.disabled = n === tokens.length - 1;
    root.querySelector('.inf-phase').textContent =
      `${step ? 'Decode ' + step : 'Prefill'} → 预测 ${tokens[n]}`;

    const row = (label, symbol, reuse = 0) =>
      `<div class="inf-row"><span>${label}</span>` +
      tokens.slice(0, n).map((word, i) => {
        if (!symbol) return `<span>${word}</span>`;
        const old = i < reuse;
        return `<span class="${old ? 'inf-reuse' : 'inf-new'}">
          ${symbol}${i + 1}<span class="inf-hidden">${old ? '复用' : '新算'}</span></span>`;
      }).join('') + '</div>';

    root.querySelector('.inf-strips').innerHTML =
      row('输入', '') + row('开 · K', 'K', reused) + row('开 · V', 'V', reused) +
      row('关', 'KV');
    root.querySelector('.tl-result').textContent =
      (step ? `复用前 ${reused} 个位置，仅新算「${tokens[n - 1]}」的 Q、K、V。`
            : '并行处理 3 个输入，建立缓存。「苹果」将在下一步输入。') +
      ` 开 / 关缓存的计算位置数：本轮 ${n - reused} / ${n}，累计 ${n} / ${totalOff}。`;
  }
  back.onclick = () => { step--; render(); };
  next.onclick = () => { step++; render(); };
  render();
});

window.TransformerLabs.register('sampling', root => {
  const words = ['苹果', '香蕉', '橘子', '面包', '电脑'];
  const base = [0.45, 0.25, 0.15, 0.10, 0.05];
  const pct = x => x > 0 && x < 0.0005 ? '&lt;0.1%' : +(100 * x).toFixed(1) + '%';
  let useP = true;

  root.innerHTML = `
    <div class="tl-controls">
      <button type="button">Top-K</button>
      <button type="button">Top-P</button>
    </div>
    <div class="inf-sliders">
      <label>Temperature <input type="range" min="0" max="2" step="0.1" value="1"><span class="tl-num"></span></label>
      <label>Top-K <input type="range" min="1" max="5" value="3"><span class="tl-num"></span></label>
      <label>Top-P <input type="range" min="0.05" max="1" step="0.05" value="0.8"><span class="tl-num"></span></label>
    </div>
    <div class="inf-chart"></div>
    <div class="tl-result" role="status"></div>
    <div class="tl-note">假设固定 Logits 为原始概率的自然对数。先调温，再任选一种截断。条长按 0–100% 绘制，显示值经四舍五入，计算用未舍入值。</div>`;

  const [byK, byP] = root.querySelectorAll('button');
  const [temp, k, p] = root.querySelectorAll('input');
  const bar = x => x === 0 ? '<span class="inf-out">排除</span>' :
    `<span class="inf-bar" style="--inf-width:${100 * x}%">${pct(x)}</span>`;

  function render() {
    const t = Number(temp.value);
    byK.setAttribute('aria-pressed', String(!useP));
    byP.setAttribute('aria-pressed', String(useP));
    k.parentElement.hidden = useP;
    p.parentElement.hidden = !useP;
    const cutoff = useP ? p : k;
    cutoff.disabled = t === 0;
    temp.nextElementSibling.textContent = t.toFixed(1);
    cutoff.nextElementSibling.textContent = useP ? Number(p.value).toFixed(2) : k.value;

    const weights = base.map((x, i) => t ? Math.pow(x, 1 / t) : Number(i === 0));
    const sum = weights.reduce((a, b) => a + b);
    const probs = weights.map(x => x / sum);
    let mass = 0;
    const cumulative = [];
    for (const x of probs) {
      mass += x;
      cumulative.push(pct(mass));
      // Include the crossing token and tolerate roundoff at exact thresholds.
      if (!t || (useP ? mass + 1e-12 >= Number(p.value) : cumulative.length === Number(k.value))) break;
    }
    const count = cumulative.length;
    root.querySelector('.inf-chart').innerHTML = `
      <span></span><span>原始</span><span>调温</span><span>截断</span><span>${t ? '归一化' : '贪心'}</span>
      ${words.map((word, i) => {
        const kept = i < count ? probs[i] : 0;
        const middle = t ? bar(probs[i]) + bar(kept) : '<span>—</span><span>—</span>';
        return `<span>${word}</span>${bar(base[i])}${middle}${bar(kept / mass)}`;
      }).join('')}`;
    const reason = useP
      ? `累计 ${cumulative.join(' → ')}，达到 ${pct(Number(p.value))}，保留前 ${count} 项。`
      : `按概率保留前 ${count} 项，合计 ${pct(mass)}。`;
    root.querySelector('.tl-result').innerHTML = t
      ? `${reason} 各项除以保留概率之和，例如苹果 ${pct(probs[0])} ÷ ${pct(mass)} ≈ ${pct(probs[0] / mass)}。`
      : 'T = 0 时直接贪心选择苹果，跳过温度缩放和截断。';
  }
  byK.onclick = () => { useP = false; render(); };
  byP.onclick = () => { useP = true; render(); };
  temp.oninput = k.oninput = p.oninput = render;
  render();
});
