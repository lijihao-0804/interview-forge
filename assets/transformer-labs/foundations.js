(() => {
  'use strict';
  const panel = document.querySelector('[data-foundation]');
  if (!panel) return;
  const tile = (title, value, tone = '') =>
    `<div class="fd-tile ${tone}"><small>${title}</small><b>${value}</b></div>`;
  const row = (...tiles) => `<div class="fd-row">${tiles.join('')}</div>`;
  const line = (label, amount, max, caption, tone = '') =>
    `<div class="fd-line"><span>${label}</span><div><i class="${tone}" style="width:${amount / max * 100}%"></i></div><b>${caption}</b></div>`;

  function experiment(title, intro, lesson, label, min, max, start, render) {
    panel.innerHTML = `<div><h2>${title}</h2><p>${intro}</p>
      <div class="fd-label"><label for="fd-input">${label}</label><output for="fd-input"></output></div>
      <div class="fd-controls"><button type="button" aria-label="减小或上一步">−</button>
        <input id="fd-input" type="range" min="${min}" max="${max}" value="${start}">
        <button type="button" aria-label="增大或下一步">＋</button></div>
        <a href="${panel.dataset.lesson}">${lesson} →</a></div>
      <div class="fd-panel"><div class="fd-plot"></div><div role="status"></div></div>`;
    const slider = panel.querySelector('input');
    const [back, forward] = panel.querySelectorAll('button');
    const plot = panel.querySelector('.fd-plot');
    function draw() {
      const v = slider.valueAsNumber;
      const [value, figure, result] = render(v);
      slider.setAttribute('aria-valuetext', value);
      panel.querySelector('output').value = value;
      back.disabled = v <= min;
      forward.disabled = v >= max;
      plot.innerHTML = figure;
      panel.querySelector('[role=status]').textContent = result;
    }
    back.onclick = () => { slider.stepDown(); draw(); };
    forward.onclick = () => { slider.stepUp(); draw(); };
    slider.oninput = draw;
    panel.hidden = false;
    draw();
  }

  const experiments = {
    os() {
      experiment('短任务多久能轮到 CPU？', '三个任务同时到达，依次需要 7、2、3 毫秒。单核运行，时间片用完就排到队尾，忽略切换开销。',
        '进入进程与线程', '时间片', 1, 7, 2, q => {
          const jobs = [7,2,3].map((left,i)=>({left, id:'ABC'[i]}));
          const queue = jobs.slice(), runs = [];
          let t = 0;
          while (queue.length) {
            const job = queue.shift(), duration = Math.min(job.left,q);
            job.start ??= t;
            runs.push(`<b class="fd-${job.id}" style="flex:${duration}" title="${job.id} · ${t}–${t+duration} ms">${job.id}</b>`);
            t += duration;
            job.left -= duration;
            if (job.left) queue.push(job);
            else job.finish = t;
          }
          return [q+' ms', `<div class="fd-axis"><span>0 ms</span><span>6 ms</span><span>12 ms</span></div>
            <div class="fd-gantt">${runs.join('')}</div>` + row(...jobs.map(j=>tile(j.id+' 完成',j.finish+' ms'))),
            `B 等了 ${jobs[1].start} ms 才开始，在第 ${jobs[1].finish} ms 完成。C 的首次响应时间是 ${jobs[2].start} ms。`];
        });
    },
    math() {
      experiment('投影为什么会有负号？', '把长度为 1 的向量绕原点旋转。虚线落到横轴的位置，就是它与横轴正向单位向量的点积。',
        '进入向量与矩阵', '两向量的夹角', 0, 36, 12, step => {
          const angle = step*5, theta = angle*Math.PI/180;
          const x = Math.cos(theta), y = Math.sin(theta);
          const u = 160+115*x, v = 140-115*y;
          const figure = `<svg viewBox="0 0 320 168" role="img" aria-label="单位向量的横坐标是 ${x.toFixed(3)}">
            <path d="M45 140A115 115 0 0 1 275 140M14 140H306M160 9V146" fill="none" stroke="var(--muted)" opacity=".65"/>
            <path d="M${u} ${v}V140" stroke="var(--muted)" stroke-dasharray="4 3"/>
            <path d="M160 140H${u}" stroke="var(--success)" stroke-width="6" stroke-linecap="round"/>
            <path d="M160 140L${u} ${v}" stroke="var(--brand)" stroke-width="3"/>
            <path d="M0 0L-11 5V-5Z" fill="var(--brand)" transform="translate(${u},${v}) rotate(${-angle})"/>
            <circle cx="${u}" cy="140" r="4.5" fill="var(--success)"/>
            <g fill="currentColor" font-size="13" text-anchor="middle"><text x="45" y="161">−1</text><text x="160" y="161">0</text><text x="275" y="161">1</text></g></svg>`;
          return [angle+'°',figure,`cos(${angle}°) = ${x.toFixed(3)}。${angle===90?'两向量正交，沿横轴没有分量。':angle>90?'投影落在原点左边，分量为负。':'投影朝右，分量为正。'}`];
        });
    },
    my() {
      experiment('同一笔库存，为什么读到两个数？', 'A 开启事务后两次普通查询，B 在中途将库存从 10 改为 7。移动 B 的提交时点，对比 InnoDB 的两种隔离级别。',
        '进入事务隔离', 'B 何时提交', 0, 2, 1, when => {
          const events = ['A 首次读','A 再次读'];
          events.splice(when,0,'B 提交');
          const first = when === 0 ? 7 : 10, second = when === 2 ? 10 : 7;
          const figure = row(...events.map((name,i)=>tile('第 '+(i+1)+' 步',name,i===when?'fd-now':''))) +
            row(tile('读已提交 · RC',first+' → '+second,'fd-good'),tile('可重复读 · RR',first+' → '+first,'fd-now'));
          return [['首次读前','两次读之间','再次读后'][when],figure,when===1?
            'RC 再次读时创建新快照，读到 7。RR 沿用第一次一致性读的快照，仍读到 10。':
            when===0?'第一次读之前就已提交，两种隔离级别都能读到 7。':'两次查询时新版本都未提交，两种隔离级别都读到 10。'];
        });
    },
    jc() {
      experiment('两次加一，结果为什么是 1？', '两个线程各执行一次 volatile 计数器的 n++。把每次操作拆成读取、计算和写回，观察交错执行。',
        '进入 volatile', '执行到第几步', 0, 6, 3, n => {
          const steps = [['读 0','读 0','算出 1','算出 1','写回 1','写回 1'],['A','B','A','B','A','B']];
          const lines = ['A','B'].map(id=>row(...steps[0].map((s,i)=>steps[1][i]===id?
            tile(id+' · '+(i+1),i<n?s:'等待', i+1===n?'fd-now':i<n?'fd-good':''):'').filter(Boolean)));
          return [n+' / 6',lines.join('')+row(tile('共享变量 n',String(n<5?0:1),'fd-now')),
            ['初始值为 0。先让 A 执行读取。','A 读到了 0，还没有写回。','B 也读到 0。两次加法用了同一个旧值。','A 的临时结果是 1，共享值还是 0。','两个线程都准备写入 1。','A 写回了 1。B 不会重新读取 n。','B 又写入 1，丢失了一次更新。volatile 不能保证整个自增操作的原子性。'][n]];
        });
    },

    vm() {
      experiment('互相引用的对象能被回收吗？', '根通过 A 连到 B，B 与 C 彼此引用。依次断开强引用，按可达性判断谁还活着。只考虑图中的强引用。',
        '进入垃圾回收基础', '断开哪条边', 0, 2, 1, step => {
          const live = [true, step<2, !step, !step];
          const node = (i,title,x,y) => `<g transform="translate(${x} ${y})">
            <rect x="-24" y="-19" width="48" height="38" rx="9" fill="${live[i]?'var(--success-soft)':'var(--soft)'}" stroke="${live[i]?'var(--success)':'var(--muted)'}"/>
            <text text-anchor="middle" y="5" fill="currentColor" font-size="15">${title}</text></g>`;
          const arrow = (x,y,to,active) => active ?
            `<path d="M${x} ${y}H${to}m-6 -5 6 5-6 5" stroke="var(--brand)" fill="none" stroke-width="2"/>` :
            `<text x="${(x+to)/2}" y="${y+6}" font-size="22" fill="currentColor" text-anchor="middle">×</text>`;
          const picture = `<svg viewBox="0 0 320 104" role="img" aria-label="${['根到 A、B、C 均可达','只剩 A 可达','三个对象均不可达'][step]}">
            ${node(0,'根',30,35)}${node(1,'A',115,35)}${node(2,'B',205,35)}${node(3,'C',290,35)}
            ${arrow(54,35,90,step<2)}${arrow(139,35,180,!step)}${arrow(229,35,265,true)}
            <path d="M290 54V79H205V55m-5 6 5-6 5 6" fill="none" stroke="var(--muted)" stroke-width="2"/></svg>`;
          return [['全部保留','断开 A → B','再断开根 → A'][step],picture,
            ['沿根出发能找到全部三个对象。','尽管 B 与 C 仍然互相引用，根已到不了它们。两者都符合回收条件。','三个对象都不可达。符合回收条件与立刻释放内存是两回事。'][step]];
        });
    },
    infra() {
      experiment('这次计算卡在算力还是带宽？', '假设 GPU 峰值为 60 TFLOP/s，显存带宽为 2 TB/s。增加每读写一字节完成的运算量，观察理论上限。',
        '进入单卡性能分析', '算术强度', 1, 60, 18, x => {
          const throughput = Math.min(60,2*x);
          const figure = `<svg viewBox="0 0 320 152" role="img" aria-label="上限为 ${throughput} TFLOP 每秒">
            <g stroke="var(--line)" stroke-width="1.5"><path d="M30 15V124H306 M30 24H306 M165 24V124" fill="none"/></g>
            <path d="M30 124L165 24H300" fill="none" stroke="var(--brand)" stroke-width="3"/>
            <path d="M${30+4.5*x} 124V${124-throughput*100/60}" stroke="var(--success)" stroke-dasharray="3 3"/>
            <circle cx="${30+4.5*x}" cy="${124-throughput*100/60}" r="5" fill="var(--success)" stroke="var(--panel)"/>
            <g font-size="12" fill="currentColor"><text x="4" y="27">60</text><text x="35" y="15">TFLOP/s</text><text x="21" y="141">0</text><text x="156" y="141">30</text><text x="288" y="141">60</text>
              <text x="63" y="69">带宽</text><text x="218" y="44">算力</text></g></svg>`;
          return [x+' FLOP/B',figure,`理论上限为 ${throughput} TFLOP/s。${x<30?'受带宽限制，提高数据复用率仍有收益。':x===30?'两条上限在这里相交。':'受算力峰值限制，增加复用不再抬高这条上限。'}`];
        });
    },
    dist() {
      experiment('五个副本，剩下几个还能写？', '固定五个投票成员，剩余节点彼此可通信。组内只有选出主节点且取得多数确认，才能提交新写入。',
        '进入分区与一致性', '失联成员', 0, 4, 2, down => {
          const online = 5-down;
          const picture = row(...Array.from({length:5},(_,i)=>
            tile('节点 '+(i+1),i<online?'可达':'失联',i<online?'fd-good':''))) +
            line('可达成员',online,5,online+' / 5','fd-active') + line('所需多数',3,5,'3 / 5','fd-clear');
          return [down+' 个',picture,online>=3?`还有 ${online} 个成员，可以凑齐 3 票。再失联 ${online-2} 个就会失去多数。`:
            `只有 ${online} 个成员，不能取得 3 票。即使它们数据相同，也不能独自提交新的写入。`];
        });
    },
    mq() {
      experiment('为什么多加一人，积压也没更快清完？', '6 个分区均分 1,200 条积压和每秒 80 条新消息。分区按图固定分配，每个消费者每秒共处理 30 条。看哪个消费者最后追上进度。',
        '进入消息积压与恢复', '消费者数量', 1, 9, 4, workers => {
          const active = Math.min(6,workers), busy = Math.ceil(6/active);
          const incoming = 80*busy/6, net = 30-incoming, backlog = 200*busy;
          const chart = row(...Array.from({length:6},(_,i)=>tile('P'+i,'C'+(i%active+1),i%active===0?'fd-now':''))) +
            line('C1 每秒收到',incoming,80,Number(incoming.toFixed(1))+' 条','fd-active')+
            line('每秒能处理',30,80,'30 条','fd-clear');
          const hint = workers>6 ? '另有 '+(workers-6)+' 人空闲。' :
            (active===4||active===5) ? '要到 6 人，C1 才会少管一个分区。' : '';
          return [workers+' 个',chart,`C1 负责 ${busy} 个分区，已有 ${backlog} 条积压。`+
            (net<0?`每秒再积压 ${-net} 条，无法清空。`:
            `全组约 ${Number((backlog/net).toFixed(1))} 秒清空积压。${hint}`)];
        });
    }
  };
  experiments[panel.dataset.foundation]();
})();
