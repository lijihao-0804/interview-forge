(() => {
  const button = (label, name) =>
    `<button type="button" aria-label="${name}">${label}</button>`;

  // Keep controls mounted so keyboard focus survives each update.
  function choices(group, labels, change) {
    group.innerHTML = labels.map((word, i) => button(word, `第 ${i + 1} 步，预测 ${word}`)).join('');
    const buttons = [...group.children];
    buttons.forEach((b, i) => b.onclick = () => change(i));
    return index => buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === index));
  }

  window.TransformerLabs.register('translate', root => {
    const source = ['我', '喜欢', '学习', '人工', '智能'];
    const words = ['I', 'like', 'learning', 'artificial', 'intelligence'];
    const weights = [
      [76, 12, 6, 3, 3], [9, 69, 14, 4, 4], [4, 14, 64, 10, 8],
      [2, 4, 9, 59, 26], [2, 3, 5, 23, 67]
    ];
    const embedding = '词嵌入与位置编码相加，每个位置得到一个 512 维向量。';
    const norm = '把子层输入与子层输出相加，再对每个位置的特征做 LayerNorm。';
    const ffn = '各位置独立使用同一组前馈网络参数，先升维，经 ReLU 后再降维。';
    // Row numbers align the final encoder memory with every decoder cross-attention.
    const encoder = [
      [1, '嵌入 + 位置', embedding],
      [2, '自注意力', '每个中文位置都能关注全部 5 个位置。Q、K、V 均来自本层输入。'],
      [3, 'Add & Norm', norm],
      [4, '前馈网络', ffn],
      [5, 'Add & Norm', norm],
      [6, '编码输出', '第 6 层输出保留全部中文位置。每个解码层用自己的投影矩阵生成 K、V，生成期间复用同一份编码结果。']
    ];
    const decoder = [
      [1, '嵌入 + 位置', '从 BOS 开始，接上已生成的英文。' + embedding],
      [2, '因果自注意力', '每行只能读取当前位置及之前的输入，未来位置在 Softmax 前被屏蔽。'],
      [3, 'Add & Norm', norm],
      [6, '交叉注意力', 'Q 来自因果自注意力后的 Add & Norm 的输出，K、V 来自编码输出。当前查询对全部中文位置的 V 加权求和。'],
      [7, 'Add & Norm', norm],
      [8, '前馈网络', ffn],
      [9, 'Add & Norm', norm],
      [10, 'Linear + Softmax', '第 6 层最后一个位置的向量经线性映射和 Softmax 得到词表分布。选出的词将加入下一步输入。']
    ];
    const tower = (layers, side) => layers.map(([row, label], i) =>
      `<div class="tr-node tr-${side}${i === layers.length - 1 ? ' tr-end' : ''}" style="grid-row:${row}">${button(label,
        `${side === 'enc' ? 'Encoder' : 'Decoder'}，${label === 'Add & Norm' ? layers[i-1][1] + ' 后的 ' : ''}${label}`)}</div>`
    ).join('');
    root.innerHTML = `
      <div class="tr-view">
        <div class="tl-controls tr-steps" role="group" aria-label="预测位置"></div>
        <div class="tr-status" aria-live="polite"></div>
        <div class="tr-head"><span>Encoder × 6</span><span>Decoder × 6</span></div>
        <div class="tr-map">
          ${tower(encoder, 'enc')}${tower(decoder, 'dec')}
          <div class="tr-mask tr-dec"></div>
          <div class="tr-link">K,V</div>
          <div class="tr-bars tr-enc"></div>
        </div>
        <div class="tl-result tr-detail" aria-live="polite"></div>
        <div class="tl-note">从上往下读。两侧各展示首个 Block 的子层，重复 6 层后输出。绿色标出上游路径。形状省略批次维。</div>
        <div class="tl-note">教学示例按词切分，省略句号和 EOS。百分比为假设的单头交叉注意力权重。</div>
      </div>`;
    const find = selector => root.querySelector(selector);
    const nodes = [...root.querySelectorAll('.tr-node')];
    let step = 0, selected = 9;
    const mark = choices(find('.tr-steps'), words, i => { step = i; render(); });
    nodes.forEach((node, i) => node.firstElementChild.onclick = () => {
      selected = i;
      inspect();
    });

    function inspect() {
      const enc = selected < encoder.length;
      const [row, label, description] = [...encoder, ...decoder][selected];
      const n = enc ? 5 : step + 1;
      const out = `[${n}, 512]`;
      let shape = out;
      if (row === 1) shape = `[${n}] → ${out}`;
      if (row === 2) shape = `权重 [8, ${n}, ${n}] → 输出 ${out}`;
      if (description === ffn) shape = `${out} → [${n}, 2048] → ${out}`;
      if (!enc && row === 6) shape = `Q [8, ${n}, 64] · K、V [8, 5, 64] · 权重 [8, ${n}, 5] → 输出 ${out}`;
      if (row === 10) shape = '[512] → [词表大小]';
      const usesMemory = !enc && row >= 6;
      nodes.forEach((node, i) => {
        node.firstElementChild.setAttribute('aria-pressed', i === selected);
        node.classList.toggle('tr-path', i < selected && (enc || i >= encoder.length || usesMemory));
      });
      find('.tr-link').classList.toggle('tr-path', usesMemory);
      find('.tr-detail').innerHTML = `<strong>${enc ? 'Encoder' : 'Decoder'} · ${label}</strong>
        <div>${description}</div><div class="tl-num">${shape}</div>`;
    }

    function render() {
      mark(step);
      const prefix = ['BOS', ...words.slice(0, step)];
      find('.tr-status').innerHTML = `输入 ${prefix.join(' ')} → 预测 <strong>${words[step]}</strong>`;
      find('.tr-mask').innerHTML = `<div>实心可读 · 斜纹遮挡</div>
        <div class="tr-grid" aria-hidden="true">${Array.from({length:25}, (_, i) => {
          const r = Math.floor(i / 5), c = i % 5;
          return `<span class="${r > step ? '' : c > r ? 'tr-blocked' : r === step ? 'tr-current' : 'tr-past'}"></span>`;
        }).join('')}</div><div>第 ${step+1} 行可读前 ${step+1} 位</div>`;
      find('.tr-bars').innerHTML = `<div>交叉注意力 · 当前行</div>${source.map((token, i) => {
        const w = weights[step][i];
        return `<div class="tr-weight"><span>${token}</span><span class="tr-track"><span style="width:${w}%"></span></span><span class="tl-num">${w}%</span></div>`;
      }).join('')}<div class="tr-reuse">${step ? '复用编码输出' : '中文只编码一次'}</div>`;
      inspect();
    }
    render();
  });

  window.TransformerLabs.register('cross', root => {
    const words = ['I', 'like', 'apples'];
    const source = ['我', '喜欢', '苹果'];
    const values = [[1, 0], [0, 1], [2, 1]];
    const weights = [[80, 15, 5], [10, 75, 15], [5, 15, 80]];
    root.innerHTML = `
      <div class="tr-view">
        <div class="tl-controls tr-steps" role="group" aria-label="选择要预测的词"></div>
        <div class="tr-caption">Encoder · 每个源词提供 K 和 V</div>
        <div class="tr-sources"></div>
        <svg class="tr-lines" viewBox="0 0 300 72" preserveAspectRatio="none" aria-hidden="true">
          ${source.map((_, i) => `<path d="M${50+i*100} 0 C${50+i*100} 36 150 36 150 72"/>`).join('')}
        </svg>
        <div class="tr-query"></div>
        <div class="tl-note tr-caption">Q 与各 K 匹配，Softmax 后权重之和为 1。线越粗，权重越大。</div>
        <div class="tl-result tr-sum" aria-live="polite"></div>
        <div class="tl-note">教学示例假设单头权重和二维 V。加权和还要经过后续网络与词表输出层，注意力权重并非译词概率。</div>
      </div>`;
    const mark = choices(root.querySelector('.tr-steps'), words, render);
    const paths = root.querySelectorAll('.tr-lines path');
    function render(step) {
      mark(step);
      const row = weights[step];
      const prefix = ['BOS', ...words.slice(0, step)].join(' ');
      const sum = [0, 1].map(j => (row.reduce((s, w, i) => s + w * values[i][j], 0) / 100).toFixed(2));
      root.querySelector('.tr-sources').innerHTML = source.map((token, i) => {
        paths[i].style.strokeWidth = 1 + row[i] / 9;
        paths[i].style.opacity = .35 + row[i] / 125;
        return `<div class="${row[i] === Math.max(...row) ? 'tr-main' : ''}"><strong>${token}</strong>
          <div class="tl-num">V=[${values[i]}]</div><div class="tl-num">${(row[i]/100).toFixed(2)}</div></div>`;
      }).join('');
      root.querySelector('.tr-query').textContent = `Decoder · ${prefix} → Q${step+1}`;
      root.querySelector('.tr-sum').innerHTML = `预测 <strong>${words[step]}</strong> 时，Q${step+1} 取回的向量
        <div class="tl-num">${row.map((w,i) => `<span>${(w/100).toFixed(2)} × [${values[i]}]</span>`).join(' + ')}
        <strong>= [${sum.join(', ')}]</strong></div>`;
    }
    render(2);
  });
})();
