window.TransformerLabs.register('norm', root => {
  const rows = [[2, 4, 6, 8], [4, 8, 3, 5], [6, 6, 9, 2]];
  const values = rows.flat();
  let selected = 1;
  let byColumn = false;

  root.innerHTML = `
    <div class="tl-controls trn-axes">
      <button type="button">LayerNorm · 按行</button>
      <button type="button">BatchNorm · 按列</button>
    </div>
    <div class="trn-matrix">
      <span></span>${rows[0].map((_, i) => `<span>特征 ${i + 1}</span>`).join('')}
      ${rows.map((row, r) => `
        <span>样本 ${r + 1}</span>
        ${row.map((x, c) => `
          <button type="button" class="tl-num" aria-label="样本 ${r + 1}，特征 ${c + 1}，值 ${x}">${x}</button>
        `).join('')}`).join('')}
    </div>
    <div class="tl-note">浅色底纹标出参与统计的值，框线标出当前值。</div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">二维示例只演示训练时的标准化，方差除以参与统计的个数。忽略 ε，省略缩放和平移。</div>`;

  const axes = root.querySelectorAll('.trn-axes button');
  const cells = root.querySelectorAll('.trn-matrix button');
  const mean = xs => xs.reduce((sum, x) => sum + x, 0) / xs.length;
  const fmt = x => Number(x.toFixed(3));

  function render() {
    const axis = i => byColumn ? i % 4 : Math.floor(i / 4);
    const included = i => axis(i) === axis(selected);
    const group = values.filter((_, i) => included(i));
    const mu = mean(group);
    const variance = mean(group.map(x => (x - mu) ** 2));
    const normalize = x => ((x - mu) / Math.sqrt(variance)).toFixed(3);
    const x = values[selected];
    axes.forEach((button, i) => button.setAttribute('aria-pressed', i === Number(byColumn)));
    cells.forEach((button, i) => {
      button.classList.toggle('trn-included', included(i));
      button.setAttribute('aria-pressed', i === selected);
    });
    root.querySelector('.tl-result').innerHTML = `
      <div>${byColumn ? '同一特征，跨样本 ↓' : '同一样本，跨特征 →'} · 均值 ${fmt(mu)}，方差 ${fmt(variance)}</div>
      <div class="tl-num">(${x} − ${fmt(mu)}) / √${fmt(variance)} ≈ ${normalize(x)}</div>
      <div class="tl-note">标准化结果（${byColumn ? '从上到下' : '从左到右'}）</div>
      <div class="trn-vector tl-num">${group.map((v, i) =>
        `<span class="${i === (byColumn ? Math.floor(selected / 4) : selected % 4) ? 'trn-current' : ''}">${normalize(v)}</span>`).join('')}</div>`;
  }

  axes.forEach((button, i) => button.addEventListener('click', () => {
    byColumn = i === 1;
    render();
  }));
  cells.forEach((button, i) => button.addEventListener('click', () => {
    selected = i;
    render();
  }));
  render();
});

window.TransformerLabs.register('loss', root => {
  const tokens = ['我', '喜欢', '吃', '苹果', 'EOS'];
  const percentages = [80, 60, 20, 90];
  let position = 2;
  const loss = percent => -Math.log(percent / 100);
  const y = percent => 100 - 20 * loss(percent);
  const curve = Array.from({ length: 100 }, (_, i) => `${i + 1},${y(i + 1)}`).join(' ');

  root.innerHTML = `
    <div class="trn-sequence">
      <div><span>输入</span><span>标签</span><span>概率</span><span>Loss</span></div>
      ${percentages.map((_, i) => `
        <button type="button">
          <span>${tokens[i]}</span><span>${tokens[i + 1]}</span>
          <span class="tl-num"></span><span class="tl-num"></span>
        </button>`).join('')}
    </div>
    <div class="tl-note">标签比输入左移一位。每列预测下一个 Token，EOS 表示序列结束。</div>
    <div class="trn-context"></div>
    <label class="trn-slider">正确标签概率
      <input type="range" min="1" max="99" step="1">
      <span class="tl-num"></span>
    </label>
    <div class="trn-plot" aria-hidden="true">
      <span>5</span><span>0</span><span>50%</span><span>100%</span>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none">
        <polyline points="${curve}" />
        <path />
      </svg>
      <div class="trn-point"></div>
    </div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">横轴为正确标签概率，纵轴为该位置的 Loss。只调整所选位置，其余三个位置的概率保持不变。</div>`;

  const buttons = root.querySelectorAll('.trn-sequence button');
  const slider = root.querySelector('input');
  function render() {
    const p = percentages[position];
    const losses = percentages.map(loss);
    const average = losses.reduce((sum, l) => sum + l, 0) / losses.length;
    buttons.forEach((button, i) => {
      button.setAttribute('aria-pressed', i === position);
      button.children[2].textContent = percentages[i] + '%';
      button.children[3].textContent = losses[i].toFixed(3);
      button.setAttribute('aria-label', `位置 ${i + 1}，输入 ${tokens[i]}，标签 ${tokens[i + 1]}，正确标签概率 ${percentages[i]}%，损失 ${losses[i].toFixed(3)}`);
    });
    root.querySelector('.trn-context').textContent =
      `看到「${tokens.slice(0, position + 1).join(' ')}」，预测「${tokens[position + 1]}」`;
    slider.value = p;
    slider.setAttribute('aria-valuetext', p + '%');
    root.querySelector('.trn-slider span').textContent = p + '%';
    root.querySelector('.trn-plot path').setAttribute('d', `M0 ${y(p)} H${p} V100`);
    const point = root.querySelector('.trn-point');
    point.style.left = p + '%';
    point.style.top = y(p) + '%';
    root.querySelector('.tl-result').innerHTML = `
      <div>位置 ${position + 1} 的 Loss <span class="tl-num">= −ln(${(p / 100).toFixed(2)}) ≈ ${losses[position].toFixed(3)}</span></div>
      <div>四个位置的平均 Loss ≈ <span class="tl-num">${average.toFixed(3)}</span></div>`;
  }

  buttons.forEach((button, i) => button.addEventListener('click', () => {
    position = i;
    render();
  }));
  slider.addEventListener('input', () => {
    percentages[position] = slider.valueAsNumber;
    render();
  });
  render();
});
