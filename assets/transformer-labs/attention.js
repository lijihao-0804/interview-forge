window.TransformerLabs.register('context', root => {
  const examples = [
    { words: ['苹果', '发布', '了', '新款', '手机'], weights: [8, 32, 3, 12, 45], meaning: '公司' },
    { words: ['苹果', '含有', '丰富', '的', '维生素'], weights: [6, 38, 10, 4, 42], meaning: '水果' }
  ];
  root.innerHTML = `
    <div class="tl-controls">
      <button type="button" class="att-choice">句子 A</button>
      <button type="button" class="att-choice">句子 B</button>
    </div>
    <div class="att-context" aria-live="polite"></div>
    <div class="tl-note">这里采用双向注意力。线越粗，权重越大。权重为教学假设，并非实测。</div>`;
  const buttons = root.querySelectorAll('button');
  const diagram = root.querySelector('.att-context');

  function show(index) {
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
    const { words, weights, meaning } = examples[index];
    diagram.innerHTML = `
      <div class="att-source">苹果</div>
      <svg viewBox="0 0 100 80" preserveAspectRatio="none" aria-hidden="true">
        ${weights.map((weight, i) => {
          const x = 10 + i * 20;
          return `<path d="M50 0 C50 32 ${x} 48 ${x} 80" vector-effect="non-scaling-stroke"
            stroke-width="${weight / 4}" opacity="${0.35 + weight / 75}"/>`;
        }).join('')}
      </svg>
      <div class="att-words">${words.map((word, i) => `
        <div class="${weights[i] >= 30 ? 'att-key' : ''}">${word}
          <div class="tl-num">${weights[i]}%</div>
        </div>`).join('')}
      </div>
      <div class="att-meaning">“${words[1]}”和“${words[4]}”提示这里的“苹果”指${meaning}。</div>`;
  }
  buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
  show(0);
});

(() => {
  const words = ['我', '喜欢', '苹果'];
  const X = [[1, 0], [0, 1], [1, 1]];
  const matrices = [[[1, 0], [0, 1]], [[1, 1], [0, 1]], [[1, 2], [3, 1]]];
  const outputs = matrices.map(W => X.map(([a,b]) => W[0].map((x,j) => a*x + b*W[1][j])));

  window.TransformerLabs.register('projection', root => {
    const names = ['Q','K','V'];
    let which = 2, row = 2, column = 1;
    root.innerHTML = `<div class="tl-controls">
      ${['Q 查询','K 键','V 值'].map(name => `<button type="button">${name}</button>`).join('')}
    </div>
    <div class="att-multiply">
      <div><strong>输入 X</strong><div class="att-matrix">${X.flat().map(n => `<span>${n}</span>`).join('')}</div></div>
      <b>×</b>
      <div><strong>W<sub></sub></strong><div class="att-matrix">${'<span></span>'.repeat(4)}</div></div>
      <b>=</b>
      <div><strong></strong><div class="att-matrix">${'<button type="button"></button>'.repeat(6)}</div></div>
    </div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">输入每行依次是“我”“喜欢”“苹果”。所有词共用同一组投影矩阵，切换 Q、K、V 时只换右侧的权重。</div>`;
    const tabs = root.querySelectorAll('.tl-controls button');
    const [left, right, result] = root.querySelectorAll('.att-matrix');
    function render() {
      const name = names[which], W = matrices[which];
      tabs.forEach((button,i) => button.setAttribute('aria-pressed', i === which));
      root.querySelector('sub').textContent = name;
      result.previousElementSibling.textContent = name;
      [...left.children].forEach((cell,i) => cell.classList.toggle('att-row', Math.floor(i/2) === row));
      [...right.children].forEach((cell,i) => {
        cell.textContent = W[Math.floor(i/2)][i%2];
        cell.classList.toggle('att-col', i%2 === column);
      });
      [...result.children].forEach((cell,i) => {
        const y = Math.floor(i/2), x = i%2;
        cell.textContent = outputs[which][y][x];
        cell.setAttribute('aria-pressed', y === row && x === column);
        cell.setAttribute('aria-label', `${words[y]} 的 ${name} 第 ${x+1} 维，${cell.textContent}`);
      });
      const terms = X[row].map((x,i) => `${x} × ${W[i][column]}`);
      root.querySelector('.tl-result').textContent =
        `“${words[row]}”的 ${name} 第 ${column+1} 维 = ${terms.join(' + ')} = ${outputs[which][row][column]}`;
    }
    tabs.forEach((b,i) => b.onclick = () => { which = i; render(); });
    [...result.children].forEach((b,i) => b.onclick = () => { row = Math.floor(i/2); column = i%2; render(); });
    render();
  });

  window.TransformerLabs.register('attention', root => {
    const [Q, K, V] = outputs;
    const dots = Q.map(([x, y]) => K.map(([u, v]) => x * u + y * v));
    const fmt = n => n === -Infinity ? '−∞' : n.toFixed(3);
    let query = 0;
    let scale = true;
    let mask = false;

    root.innerHTML = `
      <div class="tl-controls">
        <button type="button" class="att-scale">缩放 ÷√2</button>
        <button type="button" class="att-mask">因果 Mask</button>
      </div>
      <div class="tl-note">点积 QKᵀ · 颜色越深，得分越高。点选左侧 Query 切换行。</div>
      <div class="att-grid">
        <div class="att-axis">Q ↓ K →</div>
        ${words.map((word, j) => `<div>${word}<div class="tl-num">[${K[j]}]</div></div>`).join('')}
        ${dots.map((row, i) => `
          <button type="button" class="att-query" aria-label="Query ${words[i]} [${Q[i]}]">
            ${words[i]}<span class="tl-num">[${Q[i]}]</span>
          </button>
          ${row.map((dot, j) => `<div class="att-dot" style="--att-tone:${dot * 11}%"
            aria-label="${words[i]} 与 ${words[j]} 的点积为 ${dot}">${dot}</div>`).join('')}
        `).join('')}
      </div>
      <div class="att-flow" aria-live="polite"></div>`;

    const scaleButton = root.querySelector('.att-scale');
    const maskButton = root.querySelector('.att-mask');
    const queries = root.querySelectorAll('.att-query');
    const cells = root.querySelectorAll('.att-dot');
    const flow = root.querySelector('.att-flow');

    function render() {
      scaleButton.setAttribute('aria-pressed', scale);
      maskButton.setAttribute('aria-pressed', mask);
      queries.forEach((button, i) => button.setAttribute('aria-pressed', i === query));
      cells.forEach((cell, n) => {
        const i = Math.floor(n / words.length);
        cell.classList.toggle('att-selected', i === query);
        cell.classList.toggle('att-hidden', mask && n % words.length > i);
      });

      const scores = dots[query].map((dot, j) =>
        mask && j > query ? -Infinity : dot / (scale ? Math.SQRT2 : 1));
      const max = Math.max(...scores);
      const exp = scores.map(score => Math.exp(score - max));
      const sum = exp.reduce((a, b) => a + b);
      const weights = exp.map(value => value / sum);
      const output = V[0].map((_, d) => weights.reduce((z, w, j) => z + w * V[j][d], 0));

      flow.innerHTML = `
        <div class="tl-note">${!mask ? '每行独立做 Softmax，舍入前权重之和为 1。'
          : query === words.length - 1 ? '“苹果”在最后一位，没有未来位置，开启 Mask 后这行不变。'
          : '划线处是未来位置，得分设为 −∞，权重为 0。'}</div>
        <div class="att-grid att-steps">
          <div class="att-axis">${words[query]} ↓</div>
          ${words.map(word => `<div>${word}</div>`).join('')}
          <div class="att-axis">${scale ? '÷√2' : '不缩放'}</div>
          ${scores.map(s => `<div class="tl-num">${fmt(s)}</div>`).join('')}
          <div class="att-axis">Softmax</div>
          ${weights.map(w => `<div class="att-weight tl-num">${fmt(w)}
            <span style="width:${100 * w}%"></span></div>`).join('')}
          <div class="att-axis">× V</div>
          ${V.map(v => `<div class="tl-num">[${v}]</div>`).join('')}
        </div>
        <div class="tl-result">“${words[query]}”的加权和
          <span class="tl-num">z${'₁₂₃'[query]} ≈ [${output.map(fmt).join(', ')}]</span>
        </div>`;
    }
    queries.forEach((button, i) => button.addEventListener('click', () => {
      query = i;
      render();
    }));
    scaleButton.addEventListener('click', () => {
      scale = !scale;
      render();
    });
    maskButton.addEventListener('click', () => {
      mask = !mask;
      render();
    });
    render();
  });
})();
