(() => {
  const words = ['我', '喜欢', '你'];
  const embeddings = [[.2, .4, .1, .5], [.3, .1, .8, .2], [.6, .2, .3, .7]];
  const add = (a, b) => a.map((x, i) => x + b[i]);
  const vector = a => `[${a.map(x => x.toFixed(3)).join(', ')}]`;

  window.TransformerLabs.register('position', root => {
    const dim = 16, count = 64;
    const scales = Array.from({ length: dim / 2 }, (_, i) => 10000 ** (2 * i / dim));
    const rows = Array.from({ length: count }, (_, p) =>
      scales.flatMap(s => [Math.sin(p / s), Math.cos(p / s)]));
    const token = [...embeddings[0], ...Array(dim - 4).fill(0)];
    const cells = row => row.map(x =>
      `<span style="background:var(--${x < 0 ? 'warning' : 'brand'});opacity:${Math.abs(x)}"></span>`
    ).join('');

    root.innerHTML = `
      <div class="tl-controls tl-pos-key">
        <span>维度 0 → 15 · 高频到低频</span>
        <span>−1 <span class="tl-pos-scale"></span> +1</span>
      </div>
      <div class="tl-pos-plot">
        <div class="tl-pos-axis tl-num"><span>0</span><span>位置</span><span>63</span></div>
        <div class="tl-pos-map" aria-hidden="true">
          ${rows.map(cells).join('')}
          <div class="tl-pos-line"></div>
          <div class="tl-pos-band"></div>
        </div>
        <span class="tl-pos-index tl-num"></span>
        <div class="tl-pos-strip" aria-hidden="true"></div>
      </div>
      <div class="tl-controls">
        <input type="range" min="0" max="63" value="12" aria-label="位置">
        <select aria-label="查看维度对">${scales.map((_, i) =>
          `<option value="${i}">维度 ${2*i}、${2*i+1}</option>`).join('')}</select>
      </div>
      <div class="tl-note">点图或滑动选行。每对列左为 sin，右为 cos，颜色越浅越接近 0。取 d_model = 16，“我”沿用 2.2 的词向量并在末尾补零。</div>
      <div class="tl-result" aria-live="polite"></div>`;
    const slider = root.querySelector('input');
    const pair = root.querySelector('select');
    const map = root.querySelector('.tl-pos-map');
    function render() {
      const p = +slider.value, i = +pair.value, j = 2 * i;
      const slice = v => vector(v.slice(j, j + 2));
      map.style.setProperty('--tl-pos-y', `${100 * p / count}%`);
      root.querySelector('.tl-pos-plot').style.setProperty('--tl-pos-x', `${100 * j / dim}%`);
      root.querySelector('.tl-pos-index').textContent = p;
      root.querySelector('.tl-pos-strip').innerHTML = cells(rows[p]);
      root.querySelector('.tl-result').innerHTML = `
        <div>角度 θ = ${p} / 10000<sup>${j}/16</sup> ≈ ${(p / scales[i]).toFixed(5)} 弧度</div>
        <div>[sin θ, cos θ] ≈ <span class="tl-num">${slice(rows[p])}</span></div>
        <div class="tl-pos-compare">
          ${[0, p].map(k => `<span>“我”在位置 ${k} 的 E + P</span>
            <span class="tl-num">${slice(add(token, rows[k]))}</span>`).join('')}
        </div>`;
    }
    map.addEventListener('click', event => {
      const box = map.getBoundingClientRect();
      slider.value = Math.floor(count * (event.clientY - box.top) / box.height);
      pair.selectedIndex = Math.min(scales.length - 1,
        Math.floor(scales.length * (event.clientX - box.left) / box.width));
      render();
    });
    slider.addEventListener('input', render);
    pair.addEventListener('change', render);
    render();
  });

  window.TransformerLabs.register('order', root => {
    // Section 2.2 uses illustrative vectors, independent of the sinusoidal demo.
    const positions = [[0, 1, 0, 1], [.8, .5, .1, .9], [.9, -.4, .2, .9]];
    const orders = [[0, 1, 2], [2, 1, 0]];
    root.innerHTML = `
      <div class="tl-controls">
        <button type="button" aria-pressed="false">加入位置向量</button>
        <select aria-label="跟踪同一个词">${words.map((w, i) =>
          `<option value="${i}">跟踪「${w}」</option>`).join('')}</select>
      </div>
      <div class="tl-note">单头双向，无掩码。用 2.2 的四维示例，Q = K = V = X。横条表示所选词对各词的注意力权重。</div>
      <div class="tl-pos-orders"></div>
      <div class="tl-result" aria-live="polite"></div>`;
    const toggle = root.querySelector('button');
    const select = root.querySelector('select');
    let enabled = false;
    function render() {
      const target = +select.value;
      toggle.setAttribute('aria-pressed', String(enabled));
      const results = orders.map(order => {
        const xs = order.map((id, p) => enabled ? add(embeddings[id], positions[p]) : embeddings[id]);
        const q = xs[order.indexOf(target)];
        const scores = xs.map(x => x.reduce((s, v, j) => s + v * q[j], 0) / Math.sqrt(4));
        const exp = scores.map(s => Math.exp(s - Math.max(...scores)));
        const total = exp.reduce((a, b) => a + b);
        const weights = exp.map(v => v / total);
        const output = q.map((_, j) => xs.reduce((s, x, k) => s + weights[k] * x[j], 0));
        return { order, weights, output };
      });
      root.querySelector('.tl-pos-orders').innerHTML = results.map(({ order, weights, output }, n) =>
        `<div class="tl-pos-sentence">
          <span>${n ? 'B' : 'A'}</span>
          ${order.map((id, k) => `
            <div class="tl-pos-word ${id === target ? 'tl-pos-query' : ''}">
              ${words[id]}
              <div class="tl-pos-track"><div style="width:${100 * weights[k]}%"></div></div>
              <span class="tl-num">${(100 * weights[k]).toFixed(1)}%</span>
            </div>`).join('')}
          <div class="tl-pos-output">「${words[target]}」输出 <span class="tl-num">${vector(output)}</span></div>
        </div>`).join('');
      const distance = Math.hypot(...results[0].output.map((x, j) => x - results[1].output[j]));
      root.querySelector('.tl-result').innerHTML = `
        <div>「${words[target]}」两次输出的欧氏距离 <span class="tl-num">${distance.toFixed(4)}</span></div>
        ${enabled
          ? 'X = E + P。位置向量留在原位，换序改变了词与位置的配对。即使“喜欢”没动，它看到的键和值也变了。'
          : 'X = E。同词输出相同，输出行随输入一起换位，这叫排列等变。排列不变则要求换序后整个结果保持原样，例如对这些输出行取平均。'}`;
    }
    toggle.addEventListener('click', () => { enabled = !enabled; render(); });
    select.addEventListener('change', render);
    render();
  });
})();
