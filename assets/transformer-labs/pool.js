window.TransformerLabs.register('pool', root => {
  const tokens = ['[CLS]', 'TCP', '如何', '建立', '连接', '？', 'PAD 1', 'PAD 2', 'PAD 3'];
  const hidden = [
    [0.5, 0.2, -0.1], [0.1, 0.3, 0.4], [0.2, 0.5, -0.2],
    [0.4, 0.1, 0.3], [0.3, 0.6, 0.1], [0.3, 0.1, 0.7],
    [-0.6, 0.2, 0.5], [-0.4, 0.1, 0.6], [-0.5, 0.3, 0.4]
  ];
  const valid = 6;
  let mode = 'Mean', masked = true, selected = 1;
  const fmt = n => String(+n.toFixed(3)).replace('-', '−');
  const cells = values => values.map(v => `<span>${v}</span>`).join('');

  root.innerHTML = `
    <div class="pool-demo">
      <div class="tl-controls" role="group" aria-label="池化方式">
        <button type="button" data-mode>Mean</button>
        <button type="button" data-mode>CLS</button>
        <button type="button" data-mode>Last Token</button>
      </div>
      <div class="tl-controls">
        <button type="button" class="pool-mask"></button>
        <label>右填充 <select aria-label="右填充行数">
          <option>0</option><option>1</option><option selected>2</option><option>3</option>
        </select> 行</label>
      </div>
      <div class="tl-note">三维教学示例。固定隐藏状态，只在池化时切换掩码。[CLS] 和问号均算有效 Token。</div>
      <div class="pool-line tl-note">${cells(['Token', '维 1', '维 2', '维 3', '权重'])}</div>
      <div class="pool-matrix">${hidden.map((row, i) => `
        <button type="button" class="pool-line tl-num">
          <span>${tokens[i]}</span>
          ${row.map(x => `<span class="pool-cell" style="--pool-size:${Math.abs(x)*65}%;--pool-start:${50+Math.min(x,0)*65}%">${fmt(x)}</span>`).join('')}
          <span></span>
        </button>`).join('')}
      </div>
      <div class="pool-detail tl-note" aria-live="polite"></div>
      <div class="pool-output" aria-live="polite"></div>
    </div>`;

  const modes = root.querySelectorAll('[data-mode]');
  const mask = root.querySelector('.pool-mask');
  const pads = root.querySelector('select');
  const rows = root.querySelectorAll('.pool-matrix button');
  const detail = root.querySelector('.pool-detail');
  const output = root.querySelector('.pool-output');

  function render() {
    const count = valid + Number(pads.value);
    const end = masked ? valid : count;
    const mean = mode === 'Mean';
    const pick = mode === 'CLS' ? 0 : end - 1;
    const used = i => mean ? i < end : i === pick;
    const divisor = mean ? end : 1;
    if (selected >= count) selected = valid - 1;
    modes.forEach(b => b.setAttribute('aria-pressed', b.textContent === mode));
    mask.textContent = `Padding Mask ${masked ? '开' : '关'}`;
    mask.setAttribute('aria-pressed', masked);
    rows.forEach((row, i) => {
      row.hidden = i >= count;
      row.setAttribute('aria-pressed', selected === i);
      row.classList.toggle('pool-unused', !used(i));
      row.classList.toggle('pool-error', used(i) && i >= valid);
      row.lastElementChild.textContent = !used(i) ? '0' : mean ? `1/${end}` : '1';
    });
    const contribution = hidden[selected].map(x => used(selected) ? x / divisor : 0);
    detail.textContent = `短条左负右正。点行查看贡献 · ${tokens[selected]} × ${rows[selected].lastElementChild.textContent} ≈ [${contribution.map(fmt).join(', ')}]`;

    const sums = hidden[0].map((_, j) => hidden.reduce((s, row, i) => used(i) ? s + row[j] : s, 0));
    const vector = sums.map(x => x / divisor);
    const norm = Math.hypot(...vector);
    const error = end > valid && mode !== 'CLS';
    const reason = mean
      ? (error ? `误把 ${count-valid} 行 PAD 计入总和与分母。` : '逐列求和，除以有效 Token 数。')
      : mode === 'CLS' ? '只取首行。用 [CLS] 做检索需要相应的训练目标。'
      : error ? '直接取末行会误选 PAD。' : '取最后一个有效 Token「？」。';
    const line = (name, values, tail, style = '') =>
      `<div class="pool-line tl-num ${style}">${cells([name, ...values, tail])}</div>`;
    output.innerHTML = `
      <div class="${error ? 'pool-error' : ''}">${reason}</div>
      ${mean ? line('列和', sums.map(fmt), '÷ ' + end) : ''}
      ${line('池化', vector.map(fmt), '↓')}
      <div class="tl-note">各维同除以 L2 模长 √(${sums.map(x => x < 0 ? '(' + fmt(x) + ')²' : fmt(x) + '²').join(' + ')})${mean ? ' ÷ ' + divisor : ''} ≈ ${fmt(norm)}</div>
      ${line('单位向量', vector.map(x => fmt(x / norm)), '‖v‖=1', 'pool-unit')}
      <div class="tl-note">显示值最多保留三位小数，计算使用原值。</div>`;
  }

  modes.forEach(b => b.onclick = () => { mode = b.textContent; render(); });
  mask.onclick = () => { masked = !masked; render(); };
  pads.onchange = render;
  rows.forEach((b, i) => b.onclick = () => { selected = i; render(); });
  render();
});
