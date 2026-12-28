// The existing select owns the filter, URL state and pagination on all three pages.
(() => {
  function init() {
    const panel = document.querySelector('body[data-forge-page="catalog"] #problemGrid');
    const category = panel?.querySelector('#category');
    const count = panel?.querySelector('#resultCount');
    const grid = panel?.querySelector('#grid');
    if (!category || !count || !grid || panel.dataset.mobileCatalog) return;
    panel.dataset.mobileCatalog = 'ready';

    const phone = matchMedia('(max-width: 600px)');
    const bar = document.createElement('div');
    bar.className = 'topic-bar';
    const topics = document.createElement('div');
    topics.className = 'topic-options';
    topics.setAttribute('role', 'group');
    topics.setAttribute('aria-label', '快速切换专题');
    const back = document.createElement('button');
    back.type = 'button';
    back.textContent = '筛选';
    back.setAttribute('aria-label', '返回搜索和筛选');
    back.onclick = () => {
      panel.focus({preventScroll:true});
      panel.scrollIntoView({block:'start'});
    };
    bar.append(topics, back);

    function sync() {
      for (const button of topics.children) {
        const active = button.value === category.value;
        button.setAttribute('aria-pressed', String(active));
        if (!active) continue;
        const offset = button.offsetLeft - topics.scrollLeft;
        if (offset < 0 || offset + button.offsetWidth > topics.clientWidth) {
          topics.scrollLeft = button.offsetLeft - (topics.clientWidth - button.offsetWidth) / 2;
        }
      }
    }

    function build() {
      if (category.options.length < 2) return;
      topics.replaceChildren(...Array.from(category.options, option => {
        const button = document.createElement('button');
        button.type = 'button';
        button.value = option.value;
        button.textContent = option.value ? option.text : '全部';
        return button;
      }));
      grid.before(bar);
      sync();
    }

    topics.onclick = event => {
      const button = event.target.closest('button');
      if (!button) return;
      const scrolled = grid.getBoundingClientRect().top < bar.getBoundingClientRect().bottom - 1;
      category.value = button.value;
      category.dispatchEvent(new Event('change', {bubbles:true}));
      if (scrolled) grid.scrollIntoView({block:'start', behavior:'instant'});
    };

    // Handwriting loads options after auth. Resets can also set select.value silently.
    const optionsObserver = new MutationObserver(build);
    const resultsObserver = new MutationObserver(sync);
    function layout() {
      if (phone.matches) {
        optionsObserver.observe(category, {childList:true});
        resultsObserver.observe(count, {childList:true});
        build();
      } else {
        optionsObserver.disconnect();
        resultsObserver.disconnect();
        bar.remove();
      }
    }
    phone.addEventListener('change', layout);
    layout();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
