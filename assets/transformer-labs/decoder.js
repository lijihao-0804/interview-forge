(() => {
  'use strict';
  // A complete single-head, post-norm decoder block. Hand-picked weights make
  // the same visible arithmetic run in the book preview and the chapter.
  const vocab = ['小猫', '小狗', '爱', '吃', '鱼', '骨头', '。', 'EOS'];
  const embedding = [
    [2.4, 0, 0, 0], [0, 2.4, 0, 0], [0, 0, 0, .5], [0, 0, 0, 1],
    [0, 0, 3, .1], [0, 0, 3, .1], [0, 0, -3, 0], [0, 0, 0, 0]
  ];
  const sum = xs => xs.reduce((a, b) => a + b, 0);
  const add = (xs, ys) => xs.map((x, i) => x + ys[i]);
  function norm(xs) {
    const centered = xs.map(x => x - sum(xs) / xs.length);
    const std = Math.sqrt(sum(centered.map(x => x * x)) / xs.length + 1e-5);
    return centered.map(x => x / std);
  }
  function softmax(xs) {
    const exps = xs.map(x => Math.exp(x - Math.max(...xs)));
    return exps.map(x => x / sum(exps));
  }
  function forward(ids) {
    const rows = ids.map((id, i) => {
      const pos = [0, 0, 0, i / 10];
      const x = add(embedding[id], pos);
      const [a, b, c, d] = x;
      return {pos, x, q: [d, c], k: [a + b, .2*c], v: [a, b, .2*c, .2*d]};
    });
    // Only attend up to the current row. The output projection is the identity.
    rows.forEach((row, i) => {
      const visible = rows.slice(0, i + 1);
      row.score = visible.map(({k}) => (k[0]*row.q[0] + k[1]*row.q[1]) / Math.SQRT2);
      row.weight = softmax(row.score);
      row.z = row.x.map((_, d) => sum(visible.map(({v}, j) => row.weight[j] * v[d])));
      row.h = norm(add(row.x, row.z));
      row.ffn = row.h.map(x => .5 * Math.max(0, x));
      row.out = norm(add(row.h, row.ffn));
    });
    const [a, b, c] = rows.at(-1).out;
    const logits = [-1, -1, -1, -1, 1.8*a, 1.8*b, 2.2*c, -4*c-5];
    const probs = softmax(logits);
    const winner = probs.indexOf(Math.max(...probs));
    return {rows, logits, probs, winner};
  }

  const percent = v => (100*v).toFixed(1) + '%';
  const num = x => Number(x.toFixed(2));
  const choose = `<div class="dec-choose" role="group" aria-label="切换主语">
    <button type="button">小猫</button><button type="button">小狗</button></div>`;
  const preview = document.querySelector('.tl-preview');
  if (preview) {
    preview.innerHTML = `<div class="dec-prompt">${choose}<span>爱</span><span>吃</span><b>?</b></div>
      <div class="dec-forecast" aria-live="polite"></div>
      <div class="tl-note">手设参数的教学模型 · 词表共 8 项</div>`;
    const buttons = preview.querySelectorAll('button');
    function predict(i) {
      buttons.forEach((b, j) => b.setAttribute('aria-pressed', i === j));
      const {probs, winner} = forward([i, 2, 3]);
      const scores = [probs[4], probs[5], 1-probs[4]-probs[5]];
      preview.querySelector('.dec-forecast').innerHTML = scores.map((score, j) =>
        `<div class="${winner === j + 4 ? 'dec-win' : ''}"><span>${['鱼','骨头','其他'][j]}</span>
         <div><i style="width:${score*100}%"></i></div><span class="tl-num">${percent(score)}</span></div>`
      ).join('');
    }
    buttons.forEach((b, i) => b.onclick = () => predict(i));
    predict(0);
  }

  window.TransformerLabs.register('decoder', root => {
    const stages = ['切词', '查向量', '加位置', '算权重', '混合信息', '加工特征', '选词'];
    let ids = [0, 2, 3], step = 0, finished = false;
    root.innerHTML = `
      <div class="dec-prompt">${choose}<span class="dec-text"></span><b></b></div>
      <div class="dec-stages">${stages.map((s,i) => `<button type="button">${i+1} ${s}</button>`).join('')}</div>
      <div class="dec-screen" aria-live="polite"></div>
      <div class="dec-footer"><button type="button">上一步</button><span class="tl-num"></span><button type="button"></button></div>
      <div class="tl-note">参数为手工设定，所有数值都在本页计算，显示时取近似值。模型仅用于说明计算步骤。</div>`;
    const subjects = root.querySelectorAll('.dec-choose button');
    const tabs = root.querySelectorAll('.dec-stages button');
    const [prev, next] = root.querySelectorAll('.dec-footer button');
    const screen = root.querySelector('.dec-screen');
    const vector = values => `<div class="dec-vec">${values.map(v =>
      `<span style="--v:${Math.min(65,Math.abs(v)*23)}%;--tone:var(--${v<0?'warning':'brand'})">${num(v)}</span>`
    ).join('')}</div>`;
    const line = (label, values) => `<div class="dec-line"><span>${label}</span>${vector(values)}</div>`;

    function render() {
      const {rows, logits, probs, winner} = forward(ids);
      const last = rows.at(-1), words = ids.map(id => vocab[id]), word = words.at(-1);
      subjects.forEach((b, i) => b.setAttribute('aria-pressed', ids[0] === i));
      tabs.forEach((b, i) => b.setAttribute('aria-pressed', step === i));
      root.querySelector('.dec-text').textContent = words.slice(1).join(' ');
      root.querySelector('.dec-prompt b').textContent = finished ? '结束' : step === 6 ? vocab[winner] : '?';
      let explanation, visual;
      if (step === 0) {
        explanation = '把输入切成词元（Token），再查词表得到编号。编号只用来查表，大小不表示词义。';
        visual = `<div class="dec-tokens">${words.map((w,i) =>
          `<div><strong>${w}</strong><span>↓</span><span class="tl-num">ID ${ids[i]}</span></div>`
        ).join('')}</div><div class="tl-note">这个词表按词切分。真实分词器也可能把一个词切成多个片段。</div>`;
      } else if (step === 1) {
        explanation = '用编号取出对应的 Embedding。每个词有 4 个数，切换主语只会改变第一行。';
        visual = ids.map((id,i) => line(words[i], embedding[id])).join('');
      } else if (step === 2) {
        explanation = '把位置向量加到词向量上。本例只给第 4 维加上位置编号的十分之一，位置从 0 开始。';
        visual = line(word, embedding[ids.at(-1)]) + line('＋位置', last.pos) + line('输入 X', last.x);
      } else if (step === 3) {
        explanation = `最后的“${word}”用查询 Q 和每个可见词的键 K 做点积，再除以 √2。Softmax 把这些分数变成合计为 1 的权重。`;
        visual = `<div class="dec-q">Q = [${last.q.map(num).join(', ')}]</div>
          <div class="dec-table"><span>词</span><span>K</span><span>得分</span><span>权重</span>
          ${rows.map((r,i)=>`<strong>${words[i]}</strong><span>[${r.k.map(num).join(', ')}]</span>
            <span>${num(last.score[i])}</span><span class="dec-fill" style="--p:${percent(last.weight[i])}">${percent(last.weight[i])}</span>`).join('')}</div>
          <div class="tl-note">输入记为 [a, b, c, d]，取 Q = [d, c]，K = [a+b, 0.2c]。每个位置只能读取自己和前面的词。</div>`;
      } else if (step === 4) {
        explanation = '按权重读取各词的值向量 V，再逐列相加。切换主语时，权重可以完全一样，带回的信息却不同。';
        visual = rows.map((r,i) => line(words[i],r.v.map(x => x * last.weight[i]))).join('') +
          line('合计 Z',last.z) + '<div class="tl-note">每一行显示权重 × V。这里 V = [a, b, 0.2c, 0.2d]。</div>';
      } else if (step === 5) {
        explanation = '先把原输入与注意力结果相加，再归一化。前馈网络逐个位置加工特征，随后再做一次残差相加与归一化。';
        visual = line('X + Z', add(last.x,last.z)) + line('归一化',last.h) +
          line('FFN',last.ffn) + line('输出',last.out) +
          '<div class="tl-note">这里只看最后一行。FFN 将负值置零、正值减半。两次归一化均使用 ε = 10⁻⁵，不做额外缩放或平移。</div>';
      } else {
        explanation = finished ? '模型选出结束标记 EOS，生成停止。切换主语，从同一组参数出发再观察一次。' :
          `最后一行映射出 8 个分数。Softmax 后，“${vocab[winner]}”的概率最高。${winner === 7 ? 'EOS 表示生成结束。' : '把它接回输入，模型就能预测下一个词。'}`;
        visual = `<div class="dec-probs">${probs.map((p,i) =>
          `<div class="${winner===i?'dec-win':''}"><span>${vocab[i]}</span><span class="tl-num">${num(logits[i])}</span>
           <div class="dec-fill" style="--p:${percent(p)}">${percent(p)}</div></div>`).join('')}</div>
          <div class="tl-note">每项依次为词、分数、概率。用输出向量 [a, b, c, d] 计算后四项分数 [1.8a, 1.8b, 2.2c, −4c−5]，前四项固定为 −1。</div>`;
      }
      screen.innerHTML = `<div class="dec-explain">${explanation}</div>${visual}`;
      root.querySelector('.dec-footer span').textContent = `${step+1} / 7`;
      prev.disabled = !step && ids.length === 3;
      next.textContent = finished ? '再来一次' : step < 6 ? '下一步' : winner === 7 ? '结束生成' : `接上“${vocab[winner]}”`;
    }
    subjects.forEach((b, i) => b.onclick = () => {
      ids = [i,2,3]; finished = false; render();
    });
    tabs.forEach((b,i) => b.onclick = () => {step=i; finished=false; render();});
    prev.onclick = () => {
      if (finished) finished = false;
      else if (step) step--;
      else { ids.pop(); step = 6; }
      render();
    };
    next.onclick = () => {
      if (finished) { ids = [ids[0],2,3]; step = 0; finished = false; }
      else if (step < 6) step++;
      else {
        const token = forward(ids).winner;
        if (token === 7) finished = true;
        else { ids.push(token); step = 0; }
      }
      render();
    };
    render();
  });
})();
