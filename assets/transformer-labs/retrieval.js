(() => {
  'use strict';

  function slider(name, title, min, max, step, value) {
    return `<label class="rt-slider">
      <span>${title}</span><span class="tl-num" aria-hidden="true"></span>
      <input type="range" name="${name}" aria-label="${title}"
        min="${min}" max="${max}" step="${step}" value="${value}">
    </label>`;
  }

  function connect(root, render) {
    const inputs = root.querySelectorAll('.rt-slider input');
    function update() {
      const values = {};
      for (const input of inputs) {
        const value = input.valueAsNumber;
        values[input.name] = value;
        input.previousElementSibling.textContent = value.toFixed(+input.step < 1 ? 2 : 0);
      }
      render(values);
    }
    for (const input of inputs) input.addEventListener('input', update);
    update();
  }

  window.TransformerLabs.register('bm25', root => {
    const y = weight => 100 - 25 * weight;
    root.innerHTML = `<div class="rt-lab">
      <div class="tl-controls rt-key">
        <span>词频权重</span><span>当前文档</span><span>平均长度（200 词）</span>
      </div>
      <div class="rt-plot" aria-hidden="true">
        ${[0, 1, 2, 3, 4].map(w => `<span class="rt-y" style="top:${y(w)}%">${w}</span>`).join('')}
        ${[0, 20, 40, 60, 80, 100].map(x => `<span class="rt-tick" style="left:${x}%"></span>`).join('')}
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <path class="rt-current"></path><path class="rt-average"></path>
        </svg>
        <span class="rt-guide"></span><span class="rt-dot"></span>
      </div>
      <div class="tl-note rt-caption">词频（次，横轴范围随词频扩大）</div>
      <div class="rt-fields">
        ${slider('f', 'TCP 出现次数', 0, 100, 1, 5)}
        ${slider('length', '文档长度（词）', 100, 10000, 100, 200)}
        ${slider('k', '词频饱和 k₁', 0.1, 3, 0.1, 1.5)}
        ${slider('b', '长度归一化 b', 0, 1, 0.05, 0.75)}
        ${slider('df', '包含 TCP 的文档数', 1, 10000, 1, 100)}
        <div class="tl-note">假设共 10,000 篇，仅查询 TCP。图中权重相当于 IDF 为 1 时的得分。</div>
      </div>
      <div class="tl-result" aria-live="polite"></div>
    </div>`;
    const get = selector => root.querySelector(selector);
    connect(root, ({ f, length, k, b, df }) => {
      const factor = 1 - b + b * length / 200;
      const weight = (freq, norm) => freq * (k + 1) / (freq + k * norm);
      const idf = Math.log1p((10000 - df + 0.5) / (df + 0.5));
      const w = weight(f, factor);
      const maxFrequency = f <= 20 ? 20 : f <= 50 ? 50 : 100;
      root.querySelectorAll('.rt-tick').forEach((tick, i) => {
        tick.textContent = maxFrequency * i / 5;
      });
      function curve(norm) {
        return Array.from({ length: 201 }, (_, i) => {
          // More samples near the origin, with a linear frequency axis.
          const ratio = (i / 200) ** 2;
          return `${i ? 'L' : 'M'}${ratio * 100} ${y(weight(ratio * maxFrequency, norm)).toFixed(3)}`;
        }).join(' ');
      }
      get('.rt-current').setAttribute('d', curve(factor));
      get('.rt-average').setAttribute('d', curve(1));
      const plot = get('.rt-plot');
      plot.style.setProperty('--rt-x', 100 * f / maxFrequency + '%');
      plot.style.setProperty('--rt-y', y(w) + '%');
      get('.tl-result').innerHTML = `IDF <span class="tl-num">${idf.toFixed(5)}</span>
        × 词频权重 <span class="tl-num">${w.toFixed(3)}</span>
        ≈ 单词得分 <strong class="tl-num">${(idf * w).toFixed(5)}</strong>
        <div class="tl-note">同词频下，平均长度文档的权重为 ${weight(f, 1).toFixed(3)}。
        两条曲线的上限均为 k₁ + 1 = ${(k + 1).toFixed(3)}。</div>`;
    });
  });

  window.TransformerLabs.register('contrast', root => {
    const samples = [
      ['positive', '正样本', 'TCP通过三次握手建立连接', 0.20],
      ['hard', '困难负样本', 'TCP通过四次挥手释放连接', 0.50],
      ['easy', '普通负样本', 'UDP是一种无连接协议', 0.10]
    ];
    const position = loss => 100 * Math.log1p(loss) / Math.log(202);
    root.innerHTML = `<div class="rt-lab">
      <div>TCP如何建立连接？</div>
      <div class="tl-note">拖动余弦相似度，横条显示 Softmax 概率。仅作教学示意，不更新模型参数。</div>
      ${samples.map(([name, title, sentence, value]) => `
        <div class="rt-sample rt-${name}">
          <div>${slider(name, title + '相似度', -1, 1, 0.01, value)}
            <div class="tl-note">${sentence}</div>
          </div>
          <div class="rt-prob"><div class="rt-track"><div></div></div><span class="tl-num"></span></div>
        </div>`).join('')}
      <div class="rt-fields">
        ${slider('tau', '温度 τ', 0.01, 1, 0.01, 0.05)}
        <div class="tl-note rt-effect"></div>
      </div>
      <div class="tl-result">
        <div aria-live="polite">InfoNCE Loss = −ln(正样本概率) <strong class="tl-num"></strong></div>
        <div class="rt-scale" aria-hidden="true">
          <div class="rt-track"><div></div></div>
          ${[0, 1, 5, 20, 100, 201].map(n => `<span class="rt-tick" style="left:${position(n)}%">${n}</span>`).join('')}
        </div>
        <div class="tl-note">损失越小越好，刻度按 ln(1 + Loss) 缩放。</div>
      </div>
    </div>`;

    const bars = root.querySelectorAll('.rt-prob');
    connect(root, values => {
      const logits = samples.map(([name]) => values[name] / values.tau);
      const max = Math.max(...logits);
      const weights = logits.map(z => Math.exp(z - max));
      const sum = weights.reduce((a, b) => a + b);
      const loss = max - logits[0] + Math.log(sum);
      bars.forEach((bar, i) => {
        const pct = 100 * weights[i] / sum;
        bar.querySelector('.rt-track div').style.width = pct + '%';
        bar.querySelector('span').textContent = pct < 0.01 ? '<0.01%' :
          pct > 99.99 ? '>99.99%' : pct.toFixed(2) + '%';
      });
      const gap = values.positive - Math.max(values.hard, values.easy);
      root.querySelector('.rt-effect').textContent = gap > 0
        ? '正样本领先，降低温度会提高它的概率。'
        : gap < 0 ? '负样本领先，降低温度会让概率更集中在最高分上。'
        : '最高分并列，改变温度也无法拉开同分样本的概率。';
      root.querySelector('.tl-result strong').textContent = loss < 0.0001 ? '< 0.0001' : '≈ ' + loss.toFixed(4);
      root.querySelector('.rt-scale .rt-track div').style.width = position(loss) + '%';
    });
  });
})();
