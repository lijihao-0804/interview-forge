(() => {
  'use strict';
  const panel = document.querySelector('[data-preview]');
  if (!panel) return;
  // The book opens with a small, self-contained question. All positions and
  // results below are recomputed from the same inputs on every change.
  function preview(title, intro, label, min, max, initial, render) {
    panel.innerHTML = `<div><h2>${title}</h2><div>${intro}</div>
      <label class="pv-control">${label} <output for="pv-range"></output>
        <input type="range" id="pv-range" min="${min}" max="${max}" value="${initial}">
      </label></div>
      <div class="pv-example"><div class="pv-drawing" aria-hidden="true"></div>
        <div class="pv-readout" aria-live="polite"></div></div>`;
    const slider = panel.querySelector('input');
    function update() {
      const {value, picture, result} = render(Number(slider.value));
      panel.querySelector('output').value = value;
      slider.setAttribute('aria-valuetext', value);
      panel.querySelector('.pv-drawing').innerHTML = picture;
      panel.querySelector('.pv-readout').textContent = result;
    }
    slider.addEventListener('input', update);
    update();
    panel.hidden = false;
  }

  function cells(items, states, cols = items.length) {
    return `<div class="pv-grid" style="--cols:${cols}">${items.map((item, i) =>
      `<span class="${states(i)}">${item}</span>`).join('')}</div>`;
  }

  const demos = {
    ml() {
      preview('新样本属于哪一类？', '沿横轴移动星号。找出最近的三个邻居，让它们各投一票。', '样本位置', 0, 100, 52, x => {
        const points = [[6,23],[19,81],[34,46],[39,72],[60,59],[73,14],[82,85],[95,48]];
        const nearest = points.map(([a,b],i) => [i, Math.hypot(x-a,50-b)])
          .sort((a,b) => a[1]-b[1]).slice(0,3).map(pair => pair[0]);
        const count = nearest.filter(i => i < 4).length;
        const picture = `<svg viewBox="-6 -6 312 116" width="100%">
          ${[0,25,50,75,100].map(y => `<path class="pv-line" d="M0 ${y}h300"/>`).join('')}
          ${nearest.map(i => `<path class="pv-vote" d="M${x+100} 50L${points[i][0]+100} ${points[i][1]}"/>`).join('')}
          ${points.map(([a,b],i) => i<4 ? `<circle cx="${a+100}" cy="${b}" r="5" fill="var(--brand)"/>` :
            `<rect x="${a+95}" y="${b-5}" width="10" height="10" fill="var(--success)"/>`).join('')}
          <text x="35" y="56" fill="var(--brand)">圆形</text><text x="236" y="56" fill="var(--success)">方形</text>
          <text x="${x+100}" y="56" font-size="19" text-anchor="middle" fill="var(--text)" stroke="var(--panel)" stroke-width="2" paint-order="stroke">★</text>
        </svg>`;
        return {value: 'x = '+x, picture, result: `圆形 ${count} 票，方形 ${3-count} 票。预测为${count>1?'圆形':'方形'}。`};
      });
    },
    dl() {
      preview('卷积核在哪里看到了边缘？', '移动 2 × 2 窗口。每次把右列的和减去左列的和，差值越大，向右变亮越明显。', '滑动窗口', 1, 9, 2, step => {
        const img = [0,0,2,2, 0,0,2,2, 0,1,2,2, 0,1,1,2];
        const start = i => Math.floor(i/3)*4 + i%3;
        const patch = i => [0,1,4,5].map(d => start(i)+d);
        const values = Array.from({length:9}, (_,i) => {
          const [a,b,c,d] = patch(i).map(j => img[j]);
          return b+d-a-c;
        });
        const target = step-1;
        const [a,b,c,d] = patch(target).map(j => img[j]);
        const picture = `<div class="pv-kernel">${cells(img,i=>patch(target).includes(i)?'pv-on':'',4)}
          <b>→</b>${cells(values,i=>i===target?'pv-ok':'',3)}</div>`;
        return {value: step+' / 9', picture, result: `第 ${Math.floor(target/3)+1} 行第 ${target%3+1} 列，(${b} + ${d}) − (${a} + ${c}) = ${values[target]}。`};
      });
    },
    rd() {
      preview('六次请求，要查几次数据库？', '缓存一开始为空。未命中时查库并写入，命中不会延长过期时间。试着调整 TTL。', '过期时间', 1, 10, 4, ttl => {
        const times = [0,1,3,5,6,9];
        let expiry = 0;
        const hits = times.map(t => {
          if (t < expiry) return true;
          expiry = t + ttl;
          return false;
        });
        const n = hits.filter(Boolean).length;
        const picture = cells(times.map((t,i)=>`<small>${t} s</small>${hits[i]?'命中':'查库'}`),i=>hits[i]?'pv-ok':'pv-on');
        return {value: ttl+' 秒', picture, result: `命中 ${n} 次，查库 ${6-n} 次。最后一次写入的缓存到第 ${expiry} 秒过期。`};
      });
    },
    pg() {
      preview('查一条记录，要读哪些索引页？', '拖动目标键。先在根页比较分隔键，再到对应叶页定位索引项。这里只统计索引页。', '目标键', 1, 12, 6, key => {
        const page = Math.floor((key-1)/4);
        const picture = `<div class="pv-root">根页　5　│　9</div>
          <svg viewBox="0 0 300 25" width="100%">${[0,1,2].map(i=>`<path class="${i===page?'pv-vote':'pv-line'}" d="M150 0 V8 H${i*100+50} V25"/>`).join('')}</svg>
          <div class="pv-leaves">${[0,1,2].map(i => cells([1,2,3,4].map(n=>i*4+n),j=>i*4+j+1===key?'pv-ok':i===page?'pv-on':'')).join('')}</div>`;
        return {value: 'id = '+key, picture, result: `键值${['小于 5','在 5 到 8 之间','大于或等于 9'][page]}，从根页到第 ${page+1} 个叶页，共访问 2 个索引页。`};
      });
    },
    net() {
      preview('TCP 为什么一直确认同一个位置？', '每段 100 字节，从序号 1 开始。第二段丢失，后面的段先到达。拖到最后，看重传如何补齐缺口。', '到达次序', 1, 5, 3, step => {
        const order = [0,2,3,4,1];
        const arrived = order.slice(0,step);
        const firstMissing = [0,1,2,3,4,5].find(i=>!arrived.includes(i));
        const picture = cells([0,1,2,3,4].map(i=>`<small>${1+i*100}–${(i+1)*100}</small>${i<firstMissing?'连续':arrived.includes(i)?'暂存':'待收'}`),i=>i<firstMissing?'pv-ok':arrived.includes(i)?'pv-on':'');
        return {value: step+' / 5',picture,result: `第 ${order[step-1]+1} 段${step===5?'重传':''}到达，累计 ACK = ${firstMissing*100+1}。${step===5?'前 500 字节已连续收到。':'仍在等待第 101 个字节。'}`};
      });
    }
  };
  demos[panel.dataset.preview]();
})();
