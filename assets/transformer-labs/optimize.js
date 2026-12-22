window.TransformerLabs.register('descent', root => {
  const limit = 12;
  let step = 3;
  root.innerHTML = `
    <label class="opt-slider">学习率 η <span class="tl-num"></span>
      <input type="range" min="0.1" max="2.5" step="0.1" value="1.6" aria-label="学习率">
    </label>
    <div class="tl-note">假设 L(W) = W²/2，梯度为 W，每步更新 W ← W − ηW。调节 η 时从 W₀ = 4 重算轨迹。</div>
    <svg class="opt-plot" viewBox="0 0 360 182" role="img"></svg>
    <div class="tl-controls">
      <button type="button">上一步</button>
      <span class="tl-num"></span>
      <button type="button">下一步</button>
    </div>
    <div class="tl-result" aria-live="polite"></div>
    <div class="tl-note">实心点为当前参数，虚线指向下一步，菱形为最优点。坐标范围随轨迹扩大。</div>`;

  const rate = root.querySelector('input');
  const plot = root.querySelector('svg');
  const [back, next] = root.querySelectorAll('button');
  const [value, count] = root.querySelectorAll('.tl-num');
  const fmt = n => n && Math.abs(n) < 0.001 ? n.toExponential(2) : String(+n.toFixed(3));

  function draw() {
    const eta = rate.valueAsNumber;
    const path = [4];
    for (let i = 0; i <= step; i++) {
      const w = path[i];
      path.push(w - eta * w);
    }
    const preview = path.pop();
    const w = path[step];
    const showNext = step < limit && w !== 0;
    const extent = Math.max(...path.map(Math.abs), showNext ? Math.abs(preview) : 0);
    const x = v => 180 + 140 * v / extent;
    const y = v => 154 - 126 * (v / extent) ** 2;
    const point = v => `${x(v)},${y(v)}`;
    value.textContent = eta.toFixed(1);
    count.textContent = `第 ${step} / ${limit} 步`;
    back.disabled = step === 0;
    next.disabled = !showNext;
    plot.setAttribute('aria-label', `二次损失曲线，第 ${step} 步，W 为 ${fmt(w)}，最优点为 0`);
    plot.innerHTML = `
      <path d="M12 154H348 M180 12V154" stroke="var(--line)" />
      <path d="M40 28 Q180 280 320 28" fill="none" stroke="var(--muted)" stroke-width="1.6"/>
      <g fill="var(--muted)" text-anchor="middle">
        <text x="180" y="12">L(W)</text><text x="348" y="148">W</text>
        <text x="40" y="174">${fmt(-extent)}</text><text x="180" y="174">0</text>
        <text x="320" y="174">${fmt(extent)}</text>
      </g>
      <path d="M180 147l7 7-7 7-7-7Z" fill="var(--success)"/>
      <g stroke="var(--brand)" stroke-width="2" fill="var(--panel)">
        <polyline points="${path.map(point).join(' ')}" fill="none" opacity=".65"/>
        ${path.slice(0, step).map(v => `<circle cx="${x(v)}" cy="${y(v)}" r="3"/>`).join('')}
      </g>
      ${showNext ? `<g stroke="var(--warning)" stroke-width="2.5" fill="var(--panel)">
        <path d="M${point(w)} L${point(preview)}" stroke-dasharray="5 4"/>
        <circle cx="${x(preview)}" cy="${y(preview)}" r="4"/>
      </g>` : ''}
      <circle cx="${x(w)}" cy="${y(w)}" r="5" fill="var(--brand)"/>`;

    const trend = eta < 1 ? '同侧收敛，学习率越小，靠近 0 越慢。'
      : eta === 1 ? '一步到达最优点，梯度变为 0。'
      : eta < 2 ? '每步都越过 0，但离 0 越来越近，振荡收敛。'
      : eta === 2 ? '在两侧等幅振荡，损失不变。'
      : '每步都越过 0，且离 0 越来越远，损失发散。';
    root.querySelector('.tl-result').innerHTML = `
      <div class="tl-num">W = ${fmt(w)}　L = ${fmt(w * w / 2)}</div>
      ${showNext ? `下一步移动 ${fmt(Math.abs(eta * w))}，W 变为 ${fmt(preview)}。` : ''}
      ${trend}`;
  }
  rate.oninput = draw;
  back.onclick = () => { step--; draw(); };
  next.onclick = () => { step++; draw(); };
  draw();
});

window.TransformerLabs.register('batch', root => {
  // Store hundredths so ranking and displayed scores agree, including ties.
  const before = [[20, 50, 10], [30, 20, 40], [60, 30, 10]];
  const after = [[90, 20, 10], [20, 80, 20], [20, 10, 70]];
  const topics = ['TCP', 'BFD', 'RAG'];
  root.innerHTML = `
    <label class="opt-slider">训练进度 <span class="tl-num"></span>
      <input type="range" min="0" max="100" step="10" value="0" aria-label="训练进度（百分比）">
    </label>
    <div class="tl-note">取前文三组样本演示。余弦相似度由假设的训练前后数据线性插值，非实测。</div>
    <div class="opt-grid">
      <span>候选</span>${topics.map((t, i) => `<span>P${i + 1}<br>${t}</span>`).join('')}
      ${topics.map((t, i) => `
        <span>Q${i + 1}<br>${t}</span>
        ${topics.map((_, j) => `<span class="opt-cell tl-num ${i === j ? 'opt-pos' : ''}"></span>`).join('')}
      `).join('')}
    </div>
    <div class="tl-note">对角线是正样本，其余是批内负样本。条越长，得分越高。框出每行最高分，✓ 表示命中。</div>
    <div class="tl-result" aria-live="polite"></div>`;

  const slider = root.querySelector('input');
  const cells = root.querySelectorAll('.opt-cell');
  function draw() {
    const progress = slider.valueAsNumber;
    root.querySelector('.tl-num').textContent = progress + '%';
    let hits = 0;
    before.forEach((row, i) => {
      const scores = row.map((v, j) => v + (after[i][j] - v) * progress / 100);
      const best = Math.max(...scores);
      const hit = scores[i] === best && scores.indexOf(best) === scores.lastIndexOf(best);
      if (hit) hits++;
      scores.forEach((score, j) => {
        const cell = cells[i * topics.length + j];
        const top = score === best;
        cell.classList.toggle('opt-best', top);
        cell.style.setProperty('--opt-score', score + '%');
        cell.textContent = (score / 100).toFixed(2) + (hit && top ? '✓' : '');
      });
    });
    root.querySelector('.tl-result').textContent =
      `命中 ${hits} / ${topics.length} 行。目标是让每行正样本得分高于所有负样本，并列第一不计命中。`;
  }
  slider.oninput = draw;
  draw();
});
