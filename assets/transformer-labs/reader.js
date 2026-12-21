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
    dialog.onclose = () => {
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
      if (!small) {
        button?.remove();
        continue;
      }
      if (button) continue;
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'tl-enlarge';
      button.textContent = '放大查看';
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
    deadline = setTimeout(release, 8000);
  }
  for (const event of ['pointerdown', 'keydown', 'wheel', 'touchstart']) {
    window.addEventListener(event, release, {passive: true});
  }
  window.addEventListener('hashchange', follow);
  window.addEventListener('DOMContentLoaded', follow, {once: true});
})();
