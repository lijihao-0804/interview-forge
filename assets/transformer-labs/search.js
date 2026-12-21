window.TransformerLabs.register('rerank', root => {
  const docs = [
    ['三次握手流程', '0.92', 0.61],
    ['TCP 与 UDP', '0.89', 0.12],
    ['握手报文结构', '0.87', 0.43],
    ['两次为何不够', '0.85', 0.96],
    ['四次挥手原理', '0.81', 0.18],
  ];
  const answer = 3;
  root.innerHTML = `
    <strong>TCP 为什么需要三次握手，而不是两次握手？</strong>
    <label class="tl-controls sr-control">召回篇数
      <input type="range" min="1" max="5" value="4">
      <span class="tl-num"></span>
    </label>
    <div class="sr-flow"></div>
    <div class="tl-result" role="status"></div>
    <div class="tl-note">仅 D4 直接回答问题。连线表示同一篇文档，虚线以下未召回。两列分数均为教学假设，不能跨列比较。</div>`;
  const slider = root.querySelector('input');
  function render() {
    const n = slider.valueAsNumber;
    const ranked = docs.map((_, i) => i).slice(0, n)
      .sort((a, b) => docs[b][2] - docs[a][2]);
    root.querySelector('.tl-num').textContent = `${n} / 5`;
    const row = (i, content) => `<div class="sr-doc ${i === answer ? 'sr-answer' : ''}">${content}</div>`;
    const paths = ranked.map((i, j) => `
      <path class="${i === answer ? 'sr-answer' : ''}"
        d="M0 ${i + .5} C45 ${i + .5} 55 ${j + .5} 100 ${j + .5}"
        vector-effect="non-scaling-stroke"/>`).reverse().join('');
    root.querySelector('.sr-flow').innerHTML = `
      <div>初排 · 相似度</div><div></div><div>精排 · 得分</div>
      <div>${docs.map(([title, score], i) =>
        row(i, `D${i + 1} <span>${title}</span><span class="tl-num">${score}</span>`)
      ).join('')}</div>
      <svg aria-hidden="true" viewBox="0 0 100 5" preserveAspectRatio="none">${paths}</svg>
      <div>${ranked.map((i, j) =>
        row(i, `${j + 1}. D${i + 1} <span class="tl-num">${docs[i][2]}</span>`)
      ).join('')}</div>
      ${n < docs.length ? `<div class="sr-cut" style="height:${(5 - n) * 20}%">未召回</div>` : ''}`;
    root.querySelector('.tl-result').textContent = ranked.includes(answer)
      ? `候选命中 1/1 · D4 从第 4 升至第 1，Top-1 由未命中变为命中。`
      : `候选命中 0/1 · D4 排第 4，未进入前 ${n} 篇。精排后 Top-1 仍未命中。`;
  }
  slider.addEventListener('input', render);
  render();
});

window.TransformerLabs.register('index', root => {
  // Symmetric pairs keep each centroid at the mean of its ten vectors.
  const centers = [[90, 75], [270, 75], [270, 225], [90, 225]];
  const offsets = [[24, 63], [-14, 53], [62, 39], [-65, 22], [35, -21]];
  const points = centers.flatMap(([x, y]) => offsets.flatMap(([dx, dy]) =>
    [[x + dx, y + dy], [x - dx, y - dy]]));
  let query = [245, 144];
  const k = 5;
  const distance = ([x, y], [a, b]) => (x - a) ** 2 + (y - b) ** 2;
  const nearest = (q, vectors, ids = vectors.map((_, i) => i)) => ids
    .sort((a, b) => distance(q, vectors[a]) - distance(q, vectors[b]) || a - b);
  const lists = centers.map(() => []);
  points.forEach((p, i) => lists[nearest(p, centers)[0]].push(i));
  root.innerHTML = `
    <label class="tl-controls sr-control">探测分区数 nprobe
      <input type="range" min="1" max="4" value="2">
      <span class="tl-num"></span>
    </label>
    <div class="sr-map">
      <svg viewBox="0 0 360 300" tabindex="0" role="application"
        aria-label="二维查询点，方向键移动，按住 Shift 微调"></svg>
      <div>
        <div class="sr-key">
          <span class="sr-query">◆ 查询点</span><span>＋ 簇中心</span>
          <span class="sr-probe">■ 探测区</span><span class="sr-hit">◎ 命中</span>
          <span class="sr-miss">○ 漏检</span><span>● 普通向量</span>
        </div>
        <div class="tl-note">点击、拖动或用方向键移动查询点，按住 Shift 微调。圆环标出全库精确 Top-5。</div>
      </div>
    </div>
    <div class="tl-result" role="status"></div>
    <div class="tl-note">二维 IVF_FLAT 示意。每区由 1 万个向量缩为 10 个，固定中心，按欧氏距离就近分簇、选区和排序，同距按编号。全库扫描仅作对照，候选量不代表实际延迟。</div>`;
  const slider = root.querySelector('input');
  const svg = root.querySelector('svg');
  function render() {
    const n = slider.valueAsNumber;
    const probes = nearest(query, centers).slice(0, n);
    const candidates = probes.flatMap(i => lists[i]);
    const exact = nearest(query, points).slice(0, k);
    const result = nearest(query, points, candidates).slice(0, k);
    const hits = exact.filter(i => result.includes(i)).length;
    const names = probes.map(i => 'ABCD'[i]).join('、');
    root.querySelector('.tl-num').textContent = `${n} / 4`;
    svg.innerHTML = centers.map(([x, y], i) => `
      <rect x="${x - 90}" y="${y - 75}" width="180" height="150"
        fill="${probes.includes(i) ? 'var(--brand-soft)' : 'var(--panel)'}" stroke="var(--line)"/>
      <path d="M${x - 6} ${y}h12 M${x} ${y - 6}v12" stroke="var(--text)" stroke-width="2"/>
      <text x="${x + 10}" y="${y + 5}" fill="var(--text)">${'ABCD'[i]}</text>`).join('') +
      points.map(([x, y], i) => `
        <circle cx="${x}" cy="${y}" r="4" fill="${candidates.includes(i) ? 'var(--brand)' : 'var(--muted)'}"/>
        ${exact.includes(i) ? `<circle cx="${x}" cy="${y}" r="8" fill="none"
          stroke="${result.includes(i) ? 'var(--success)' : 'var(--warning)'}"
          stroke-width="2.5" stroke-dasharray="${result.includes(i) ? 'none' : '4 2'}"/>` : ''}`).join('') +
      `<path transform="translate(${query.join(' ')})" d="M0 -7L7 0 0 7 -7 0Z"
        fill="var(--text)" stroke="var(--panel)" stroke-width="1.5"/>`;
    root.querySelector('.tl-result').textContent =
      `探测 ${names} · 候选 ${candidates.length}/40 · 精确 Top-5 命中 ${hits}/${k}（${hits / k * 100}%）`;
  }
  function move(x, y) {
    query = [Math.max(8, Math.min(352, Math.round(x))), Math.max(8, Math.min(292, Math.round(y)))];
    render();
  }
  function pointer(event) {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    move(p.x, p.y);
  }
  svg.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    svg.setPointerCapture(event.pointerId);
    pointer(event);
  });
  svg.addEventListener('pointermove', event => {
    if (svg.hasPointerCapture(event.pointerId)) pointer(event);
  });
  svg.addEventListener('keydown', event => {
    const delta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!delta) return;
    event.preventDefault();
    const step = event.shiftKey ? 1 : 6;
    move(query[0] + delta[0] * step, query[1] + delta[1] * step);
  });
  slider.addEventListener('input', render);
  render();
});
