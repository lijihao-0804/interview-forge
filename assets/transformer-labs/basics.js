window.TransformerLabs.register('vectors', root => {
  const words = ['苹果', '香蕉', '电脑'];
  const vectors = [[0.82, 0.75, 0.12], [0.79, 0.81, 0.15], [0.13, 0.08, 0.92]];
  const cosine = (a, b) => (a.reduce((sum, x, i) => sum + x * b[i], 0)
    / (Math.hypot(...a) * Math.hypot(...b))).toFixed(4);

  root.innerHTML = `
    <div class="tl-controls">纵轴
      <button type="button">第 2 维</button>
      <button type="button">第 3 维</button>
    </div>
    <div class="bs-vectors">
      <svg viewBox="0 0 256 252" role="img" class="bs-plot"></svg>
      <div>
        <div class="tl-note">与“苹果”的余弦相似度</div>
        <div class="bs-scores"></div>
        <div class="tl-result" role="status"></div>
      </div>
    </div>
    <div class="tl-note">沿用上表的教学假设。“近”指向量方向接近，夹角越小，余弦越接近 1。</div>`;
  const buttons = root.querySelectorAll('button');
  const plot = root.querySelector('svg');
  function draw(axis) {
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', i + 1 === axis));
    const projected = vectors.map(v => [v[0], v[axis]]);
    plot.setAttribute('aria-label', `横轴第 1 维，纵轴第 ${axis + 1} 维。` +
      projected.map((v, i) => `${words[i]}（${v.join('，')}）`).join('，'));
    plot.innerHTML = `
      <path d="M24 20H224V220 M124 20V220 M24 120H224" stroke="var(--line)" fill="none"/>
      <path d="M24 20V220H224" stroke="var(--muted)" fill="none"/>
      <text x="6" y="24">1</text><text x="10" y="235">0</text>
      <text x="220" y="237">1</text><text x="103" y="240">第 1 维</text>
      <text x="24" y="14">第 ${axis + 1} 维</text>
      ${projected.map(([a, b], i) => {
        const x = 24 + 200 * a, y = 220 - 200 * b;
        const color = ['var(--brand)', 'var(--success)', 'var(--warning)'][i];
        const [dx, dy] = [[7, 16], [-36, -9], [9, -4]][i];
        return `<path d="M24 220L${x} ${y}" stroke="${color}" stroke-width="2"
                   stroke-dasharray="${i === 1 ? '5 3' : 'none'}"/>
                <circle cx="${x}" cy="${y}" r="3.5" fill="${color}"/>
                <text x="${x + dx}" y="${y + dy}">${words[i]}</text>`;
      }).join('')}`;
    root.querySelector('.bs-scores').innerHTML = `
      <span>词语</span><span>二维投影</span><strong>三维原值</strong>
      ${[1, 2].map(i => `<span>${words[i]}</span>
        <span class="tl-num">${cosine(projected[0], projected[i])}</span>
        <strong class="tl-num">${cosine(vectors[0], vectors[i])}</strong>`).join('')}`;
    root.querySelector('.tl-result').textContent = axis === 1
      ? '只看前两维，“电脑”的投影虽短，方向却和“苹果”很接近。补回第三维的 0.92 后，三维余弦显示“香蕉”与“苹果”更近。'
      : '第三维上，“苹果”和“香蕉”只有 0.12 和 0.15，“电脑”却有 0.92。合看三维，“苹果”与“香蕉”的夹角更小。';
  }
  buttons.forEach((button, i) => button.addEventListener('click', () => draw(i + 1)));
  draw(1);
});

window.TransformerLabs.register('path', root => {
  const words = ['我', '喜欢', '吃', '苹果'];
  const options = words.map(word => `<option>${word}</option>`).join('');
  root.innerHTML = `
    <div class="tl-controls">
      <label>起点 <select>${options}</select></label>
      <label>终点 <select>${options}</select></label>
    </div>
    <div class="bs-path" aria-hidden="true"></div>
    <div class="tl-result" role="status"></div>
    <div class="tl-note">粗线追踪所选信息，细线表示其他可用路径。路径长度只计跨位置传递次数，不能据此比较计算量或判断注意力权重。</div>`;
  const [start, end] = root.querySelectorAll('select');
  end.selectedIndex = 3;
  function draw() {
    const from = start.selectedIndex, to = end.selectedIndex;
    const steps = to - from;
    const node = (word, type) => `<span class="bs-token ${type}">${word}</span>`;
    const center = i => 12.5 + i * 25;
    root.querySelector('.bs-path').innerHTML = `
      <div class="bs-heading">单向 RNN <strong>${steps < 0 ? '不可达' : steps + ' 步'}</strong></div>
      <div class="bs-row">${words.map((word, i) => {
        const active = i >= from && i < to;
        return `<div class="bs-state">
          ${node(word, i === to ? 'bs-end' : i === from ? 'bs-start' : i > to ? 'bs-off' : '')}
          <span>h${i + 1}</span>
          ${i < to ? `<span class="bs-arrow ${active ? 'bs-active' : ''}"></span>` : ''}
        </div>`;
      }).join('')}</div>
      <div class="bs-heading">全局注意力 · 无因果掩码 <strong>${steps === 0 ? '自身' : '直达 1 步'}</strong></div>
      <div class="bs-row">${words.map((w, i) => node(w, i === from ? 'bs-start' : '')).join('')}</div>
      <svg class="bs-fan" width="100%" height="50">
        ${words.map((_, i) => `<line x1="${center(i)}%" y1="0" x2="${center(to)}%" y2="48"
          class="${i === from ? 'bs-active' : ''}"/>`).join('')}
      </svg>
      <div class="bs-row"><div style="grid-column:${to + 1}">${node(words[to], 'bs-end')}</div></div>`;
    const rnn = steps < 0 ? '起点在终点之后，信息无法逆向传回。'
      : steps === 0 ? '当前位置直接接收自己的输入，跨位置传递为 0 步。'
      : `按第 4.3 节的简化模型，每传一步乘 0.5，“${words[from]}”的输入在 h${to + 1} 中的系数为 0.5^${steps} = ${0.5 ** steps}。`;
    root.querySelector('.tl-result').textContent =
      `单向 RNN 在“${words[to]}”处只能利用${words.slice(0, to + 1).join('、')}。${rnn}无掩码时，“${words[to]}”可直接关注全部四个位置，包括自身。`;
  }
  start.addEventListener('change', draw);
  end.addEventListener('change', draw);
  draw();
});
