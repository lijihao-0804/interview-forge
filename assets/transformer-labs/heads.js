window.TransformerLabs.register('heads', root => {
  const words = ['我', '喜欢', '吃', '苹果'];
  // 每组按 Query 排行，按输入顺序排列各列。数值仅用于对比模式。
  const patterns = [
    [[70, 15, 10, 5], [10, 75, 10, 5], [5, 15, 70, 10], [5, 10, 20, 65]],
    [[15, 60, 20, 5], [40, 10, 45, 5], [5, 40, 10, 45], [5, 10, 75, 10]],
    [[25, 20, 25, 30], [20, 25, 25, 30], [20, 20, 25, 35], [30, 20, 25, 25]]
  ];
  let query = 2;
  root.innerHTML = `
    <div class="tl-controls">
      <label>头数 <select>${[1, 6, 12, 24].map(n =>
        `<option ${n === 12 ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <span class="tl-num"></span>
    </div>
    <div class="hd-source">
      <div>同一输入 X <span class="tl-num">[4, 768]</span> · 选择 Query</div>
      <div class="tl-controls">${words.map(w => `<button type="button">${w}</button>`).join('')}</div>
    </div>
    <div class="hd-flow" aria-live="polite"></div>
    <div class="tl-note">假设用双向注意力。条长表示所选 Query 的权重，每头合计 100%。模式仅为示意，实际各头可学到混合或重复的特征。</div>`;

  const select = root.querySelector('select');
  const buttons = root.querySelectorAll('button');
  function render() {
    const count = Number(select.value);
    const width = 768 / count;
    const shown = patterns.slice(0, count);
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === query));
    root.querySelector('.tl-num').textContent = `${count} × ${width} = 768 维`;
    root.querySelector('.hd-flow').innerHTML = `
      <div>↓ 每头独立投影完整的 768 维输入</div>
      <div class="tl-note">${count > 1 ? `${count} 头并行，展开前 3 头` : '单头'} · “${words[query]}”关注谁？</div>
      <div class="hd-heads">${shown.map((rows, i) => `
        <div class="hd-head">
          <div>Head ${i + 1}</div>
          <div class="tl-note">${['偏向自身', '偏向相邻', '较均匀'][i]}</div>
          ${rows[query].map((weight, j) => `
            <div class="hd-weight" style="--hd-fill:${weight}%">
              <span>${words[j]}</span><span class="tl-num">${weight}%</span>
            </div>`).join('')}
          <div>↓ Z${i + 1}</div><div class="tl-num">[4, ${width}]</div>
        </div>`).join('')}
      </div>
      <div>${count > 1 ? '沿特征维拼接全部头' : '单头输出'} <span class="tl-num">[4, 768]</span></div>
      <div class="hd-strip" aria-hidden="true">${Array.from({length: count}, (_, i) =>
        `<span>${i < 3 ? i + 1 : ''}</span>`).join('')}</div>
      <div class="tl-note">每格对应一个头的 ${width} 维，序列仍有 4 个位置</div>
      <div>↓ 输出投影 W_O <span class="tl-num">[768, 768]</span></div>
      <div class="hd-output">输出 Z <span class="tl-num">[4, 768]</span></div>`;
  }
  buttons.forEach((button, i) => button.addEventListener('click', () => {
    query = i;
    render();
  }));
  select.addEventListener('change', render);
  render();
});

window.TransformerLabs.register('mask', root => {
  const words = ['我', '喜欢', '吃', '苹果'];
  const labels = [...words.slice(1), 'EOS'];
  let causal = false;
  let padding = false;
  let selected = 0;

  root.innerHTML = `
    <div class="tl-controls">
      <button type="button">双向</button><button type="button">因果</button>
      <button type="button">加 PAD</button>
    </div>
    <div class="tl-note">按行选预测位置，按列看可见输入。假设句末标签为 EOS。</div>
    <div class="hd-grid">
      <div class="hd-line hd-header"></div>
      ${words.map(() => '<button type="button" class="hd-line"></button>').join('')}
    </div>
    <div class="hd-key"><span>● 可见</span><span>× 屏蔽</span><span class="hd-leak">答 = 可偷看标签</span></div>
    <div class="tl-result" aria-live="polite"></div>`;

  const [both, past, pad] = root.querySelectorAll('.tl-controls button');
  const rows = root.querySelectorAll('button.hd-line');
  const grid = root.querySelector('.hd-grid');
  const visible = (i, j) => j < words.length && (!causal || j <= i);

  function render() {
    both.setAttribute('aria-pressed', !causal);
    past.setAttribute('aria-pressed', causal);
    pad.setAttribute('aria-pressed', padding);
    const inputs = padding ? [...words, 'PAD'] : words;
    grid.style.setProperty('--hd-cols', inputs.length);
    grid.querySelector('.hd-header').innerHTML = ['位置', ...inputs, '标签']
      .map(w => `<span>${w}</span>`).join('');
    rows.forEach((row, i) => {
      row.setAttribute('aria-pressed', selected === i);
      row.innerHTML = `<span>${words[i]}</span>` + inputs.map((_, j) => {
        if (!visible(i, j)) return '<span class="hd-off">×</span>';
        if (j === i + 1) return '<span class="hd-leak">答</span>';
        return '<span class="hd-on">●</span>';
      }).join('') + `<span>${labels[i]}</span>`;
      const context = inputs.filter((_, j) => visible(i, j)).join('、');
      const leak = visible(i, i + 1);
      row.setAttribute('aria-label', `位置 ${i + 1}，${words[i]}，可见${context}，预测${labels[i]}，${leak ? '答案泄漏' : '无直接泄漏'}`);
      if (selected !== i) return;
      const reason = leak
        ? `答案泄漏！训练时能直接读到第 ${i + 2} 列的“${labels[i]}”，生成时却没有这个输入。`
        : i === words.length - 1
          ? 'EOS 只在标签中，这一行两种模式都看不到答案。'
          : `因果掩码挡住了“${labels[i]}”及其后的输入，模型只能根据前缀预测。`;
      root.querySelector('.tl-result').innerHTML = `
        <div>位置 ${i + 1} 可见「${context}」 → 预测 <strong>${labels[i]}</strong></div>
        <div>${reason}</div>
        ${padding ? '<div class="tl-note">右侧补 1 个 PAD。所有行都忽略该列，填充位置不计入损失。</div>' : ''}`;
    });
  }

  both.addEventListener('click', () => { causal = false; render(); });
  past.addEventListener('click', () => { causal = true; render(); });
  pad.addEventListener('click', () => { padding = !padding; render(); });
  rows.forEach((row, i) => row.addEventListener('click', () => {
    selected = i;
    render();
  }));
  render();
});
