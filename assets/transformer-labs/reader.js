(() => {
  'use strict';

  const filters = document.querySelectorAll('.tl-filter button');
  function selectGroup(current) {
    for (const button of filters) {
      button.setAttribute('aria-pressed', button === current);
      document.getElementById(button.getAttribute('aria-controls')).hidden = button !== current;
    }
  }
  for (const button of filters) button.addEventListener('click', () => selectGroup(button));
  if (filters.length) selectGroup(filters[0]);

  window.TransformerLabs = {
    register(key, mount) {
      const section = document.getElementById('lab-' + key);
      if (!section) return;
      const reset = section.querySelector('.tl-reset');
      function start() {
        // Replace the root as well as its children, releasing all local listeners.
        const host = document.createElement('div');
        host.className = 'tl-body';
        section.querySelector('.tl-body').replaceWith(host);
        try {
          mount(host);
          reset.hidden = false;
        } catch (err) {
          host.textContent = '演示加载失败，请刷新页面重试。';
          console.error(key, err);
        }
      }
      reset.addEventListener('click', start);
      start();
    }
  };

  // Give the reader the whole touch surface while an experiment overlaps the
  // floating site controls. Leave open menus and focused controls alone.
  const active = new Set();
  const dock = new IntersectionObserver(entries => {
    for (const e of entries) {
      if (e.isIntersecting) active.add(e.target);
      else active.delete(e.target);
    }
    document.body.classList.toggle('tl-reading', active.size > 0);
  }, {rootMargin: '-100px 0px 0px'});
  document.querySelectorAll('.tl-lab, .tl-directory').forEach(el => dock.observe(el));

  // Earlier Mermaid figures change height while the reader opens a deep link.
  // Keep the requested experiment in view until the reader starts interacting.
  const body = document.querySelector('.reader-body');
  if (!body) return;

  // Resolve the connections of the rendered Mermaid SVG, including labels
  // on parallel edges. Do not infer dependencies from position or node order.
  function traceFlow(svg, dialog, canvas, fit) {
    const nodes = new Map();
    const labels = new Map();
    const edges = [];
    const caption = el => el?.textContent.replace(/\s+/g, ' ').trim() || '';
    for (const el of svg.querySelectorAll('.node')) {
      const id = el.id.match(/-flowchart-(.+)-\d+$/)?.[1];
      if (id) nodes.set(id, el);
    }
    if (nodes.size < 4) return () => {};
    for (const el of svg.querySelectorAll('.edgeLabel [data-id]')) {
      labels.set(el.dataset.id, caption(el));
    }
    for (const el of svg.querySelectorAll('.flowchart-link')) {
      const id = el.id.slice(svg.id.length + 1);
      if (!id.startsWith('L_') || !el.hasAttribute('marker-end') || el.hasAttribute('marker-start')) continue;
      const pair = id.slice(2).replace(/_\d+$/, '');
      // Node names can contain underscores. Only resolve unambiguous pairs.
      const candidates = [...nodes.keys()].filter(k => pair.startsWith(k + '_') && nodes.has(pair.slice(k.length + 1)));
      if (candidates.length !== 1) continue;
      const from = candidates[0];
      edges.push({from, to: pair.slice(from.length + 1), el, label: labels.get(id)});
    }
    if (!edges.length || edges.length !== svg.querySelectorAll('.flowchart-link').length) return () => {};
    const panel = document.createElement('div');
    panel.className = 'tl-route';
    panel.innerHTML = `<div><label>沿线阅读 <select aria-label="选择流程节点"><option value="">点选图中节点</option></select></label>
      <button type="button">查看全图</button></div><div class="tl-neighbours" aria-live="polite"></div>`;
    const menu = panel.querySelector('select');
    const routes = panel.querySelector('.tl-neighbours');
    const clear = panel.querySelector('button');
    clear.disabled = true;
    for (const [key, el] of nodes) menu.add(new Option(caption(el), key));
    function select(key) {
      menu.value = key;
      clear.disabled = !key;
      routes.replaceChildren();
      const adjacent = new Set();
      for (const edge of edges) {
        const next = edge.from === key;
        const connected = next || edge.to === key;
        edge.el.classList.toggle('tl-connected', connected);
        if (!connected) continue;
        const other = next ? edge.to : edge.from;
        adjacent.add(other);
        const step = document.createElement('button');
        step.type = 'button';
        step.textContent = (next ? '去往 ' : '来自 ') + caption(nodes.get(other)) +
          (edge.label ? '（' + edge.label + '）' : '');
        step.addEventListener('click', () => { select(other); menu.focus({preventScroll:true}); });
        routes.append(step);
      }
      for (const [id, el] of nodes) {
        el.classList.toggle('tl-chosen', id === key);
        el.classList.toggle('tl-unrelated', !!key && id !== key && !adjacent.has(id));
      }
      if (key) nodes.get(key).scrollIntoView({block:'center', inline:'center', behavior:'instant'});
    }
    function choose(event) {
      const node = event.target.closest('.node');
      for (const [key, el] of nodes) if (el === node) select(key);
    }
    svg.classList.add('tl-flow');
    svg.addEventListener('click', choose);
    menu.onchange = () => select(menu.value);
    clear.onclick = () => { select(''); fit.click(); };
    dialog.insertBefore(panel, canvas);
    return () => {
      select('');
      svg.classList.remove('tl-flow');
      svg.removeEventListener('click', choose);
    };
  }

  // A diagram rendered at a small fraction of its natural size needs a way
  // back to readable text. Move the original SVG so marker IDs stay unique.
  function enlarge(svg) {
    const box = svg.viewBox.baseVal;
    const pre = svg.parentElement;
    pre.style.height = pre.offsetHeight + 'px';
    const dialog = document.createElement('dialog');
    dialog.className = 'tl-diagram';
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-label', '放大图表');
    dialog.innerHTML = `<div class="tl-controls">
      <button type="button" aria-label="缩小">−</button><output></output>
      <button type="button" aria-label="放大">＋</button>
      <button type="button">适应宽度</button><button type="button" autofocus>关闭</button>
      </div><div class="tl-scroll" tabindex="0" aria-label="图表，可横向或纵向滚动"></div>`;
    const [minus,plus,fit,close] = dialog.querySelectorAll('button');
    const canvas = dialog.querySelector('.tl-scroll');
    const original = svg.getAttribute('style');
    let zoom = 1;
    function resize(factor) {
      zoom = Math.min(4, Math.max(.05, factor));
      svg.style.width = box.width * zoom + 'px';
      svg.style.height = box.height * zoom + 'px';
      dialog.querySelector('output').textContent = Math.round(zoom * 100) + '%';
      minus.disabled = zoom <= .05;
      plus.disabled = zoom >= 4;
    }
    plus.onclick = () => resize(zoom * 1.25);
    minus.onclick = () => resize(zoom / 1.25);
    fit.onclick = () => resize((canvas.clientWidth - 32) / box.width);
    close.onclick = () => dialog.close();
    const cleanup = traceFlow(svg, dialog, canvas, fit);
    dialog.onclose = () => {
      cleanup();
      if (original === null) svg.removeAttribute('style');
      else svg.setAttribute('style', original);
      if (!pre.querySelector('svg')) pre.append(svg);
      pre.style.removeProperty('height');
      dialog.remove();
    };
    document.body.append(dialog);
    canvas.append(svg);
    dialog.showModal();
    resize(1.25);
  }
  const illustrations = new ResizeObserver(entries => {
    for (const {target: pre} of entries) {
      const figure = pre.closest('.mermaid-diagram');
      const svg = pre.querySelector('svg');
      if (!svg?.viewBox.baseVal.width) continue;
      const small = svg.clientWidth < svg.viewBox.baseVal.width * .9;
      let button = figure.querySelector('.tl-enlarge');
      const detailed = svg.querySelectorAll('.node').length >= 4;
      if (!small && !detailed) {
        button?.remove();
        continue;
      }
      if (button) {
        button.textContent = small ? '放大查看' : '展开细看';
        continue;
      }
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'tl-enlarge';
      button.textContent = small ? '放大查看' : '展开细看';
      button.onclick = () => {
        const current = pre.querySelector('svg');
        if (current) enlarge(current);
      };
      figure.append(button);
    }
  });
  body.querySelectorAll('.mermaid-diagram pre').forEach(pre => {
    illustrations.observe(pre);
    pre.addEventListener('click', () => pre.parentElement.querySelector('.tl-enlarge')?.click());
  });
  let observer;
  let deadline;
  function release() {
    observer?.disconnect();
    clearTimeout(deadline);
  }
  function follow() {
    release();
    const target = document.getElementById(location.hash.slice(1));
    if (!target?.classList.contains('tl-lab')) return;
    const align = () => target.scrollIntoView({behavior: 'instant', block: 'start'});
    align();
    observer = new ResizeObserver(align);
    observer.observe(body);
    deadline = setTimeout(release, 60000);
  }
  for (const event of ['pointerdown', 'keydown', 'wheel', 'touchstart']) {
    window.addEventListener(event, release, {passive: true});
  }
  window.addEventListener('hashchange', follow);
  window.addEventListener('DOMContentLoaded', follow, {once: true});
})();
