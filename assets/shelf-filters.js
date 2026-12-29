(() => {
  const publicCards = [...document.querySelectorAll('#moduleGrid .module-card')];
  const tracks = [...document.querySelectorAll('[data-track-filter]')];
  const categories = [...document.querySelectorAll('[data-cat-filter]')];
  const groups = [...document.querySelectorAll('[data-track-group]')];
  const notes = document.getElementById('privateTeachingShelf');
  const notesTrack = document.getElementById('projectNotesTrack');
  const search = document.getElementById('shelfSearch');
  const grid = document.getElementById('moduleGrid');
  const saved = document.getElementById('shelfSaved');
  const layouts = document.querySelectorAll('.shelf-layout [data-view]');
  const more = document.getElementById('shelfMore');
  const extras = document.getElementById('shelfExtras');
  more.addEventListener('click', () => {
    more.setAttribute('aria-expanded', String(more.getAttribute('aria-expanded') !== 'true'));
  });
  document.addEventListener('click', event => {
    if (!extras.contains(event.target) && !more.contains(event.target)) more.setAttribute('aria-expanded', 'false');
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && more.getAttribute('aria-expanded') === 'true') {
      more.setAttribute('aria-expanded', 'false');
      more.focus();
      event.stopPropagation();
    }
  }, true);
  let savedOnly = false;
  function layout(view) {
    grid.dataset.view = view === 'list' ? 'list' : 'covers';
    notes.dataset.view = grid.dataset.view;
    for (const button of layouts) {
      button.setAttribute('aria-pressed', String(button.dataset.view === grid.dataset.view));
    }
  }
  layout('covers');
  try { layout(localStorage.getItem('forge.shelf.view')); } catch (_) {}
  layouts.forEach(button => button.addEventListener('click', () => {
    layout(button.dataset.view);
    try { localStorage.setItem('forge.shelf.view', grid.dataset.view); } catch (_) {}
  }));
  const scopeToggle = document.getElementById('shelfScope');
  const result = document.getElementById('shelfResult');
  const hits = document.getElementById('chapterHits');
  const chipRow = document.getElementById('chipRow');
  const picker = document.createElement('select');
  picker.className = 'phone-category';
  picker.setAttribute('aria-label', '选择书籍分类');
  const reset = document.createElement('button');
  reset.type = 'button';
  reset.className = 'phone-reset';
  reset.textContent = '清除分类';
  chipRow.append(picker, reset);
  const jump = document.createElement('button');
  jump.type = 'button';
  jump.className = 'phone-hits';
  jump.textContent = '查看章节和题目 ↓';
  jump.addEventListener('click', () => hits.querySelector('a')?.focus());
  result.after(jump);
  const params = new URLSearchParams(location.search);
  let track = params.get('track') || '';
  if (track === '面经与实战') track = '面经与项目实战';
  let category = params.get('cat') || '';
  let timer, indexPromise, generation = 0;

  function loadIndex() {
    if (!indexPromise) {
      indexPromise = fetch('search-index.json').then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      }).catch(error => {
        indexPromise = null;
        throw error;
      });
    }
    return indexPromise;
  }

  function plainText(raw) {
    return String(raw || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  }

  function score(entry, query) {
    const clean = plainText(entry.text);
    const at = clean.toLowerCase().indexOf(query);
    return (entry.title.toLowerCase().includes(query) ? 60 : 0) +
      (entry.module_title.toLowerCase().includes(query) ? 20 : 0) +
      (at < 0 ? 0 : 30 + Math.max(0, 10 - Math.floor(at / 200)));
  }

  function highlight(node, text, query) {
    const at = text.toLowerCase().indexOf(query);
    if (at < 0) { node.textContent = text; return; }
    const mark = document.createElement('mark');
    mark.textContent = text.slice(at, at + query.length);
    node.append(text.slice(0, at), mark, text.slice(at + query.length));
  }

  function showGroup(name, entries, query) {
    if (!entries.length) return;
    const PAGE = 30;
    let shown = 0;
    const group = document.createElement('div');
    group.className = 'hit-group';
    const heading = document.createElement('h2');
    const moreBtn = document.createElement('button');
    moreBtn.type = 'button';
    moreBtn.className = 'hit-more-btn';
    moreBtn.style.cssText = 'margin:10px 0 4px;padding:7px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--brand);font:inherit;font-size:13px;font-weight:600;cursor:pointer';
    group.append(heading);
    function appendNext() {
      const slice = entries.slice(shown, shown + PAGE);
      for (const entry of slice) {
        const link = document.createElement('a');
        link.href = entry.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.className = 'hit-item';
        const title = document.createElement('span');
        title.className = 'hit-title';
        highlight(title, entry.title, query);
        const detail = document.createElement('span');
        detail.className = 'hit-snip';
        const clean = plainText(entry.text);
        const at = clean.toLowerCase().indexOf(query);
        const snippet = at < 0 ? '' : ' · ' + (at > 40 ? '…' : '') +
          clean.slice(Math.max(0, at - 40), at + query.length + 70);
        highlight(detail, entry.module_title + snippet, query);
        link.append(title, detail);
        group.insertBefore(link, moreBtn.parentNode === group ? moreBtn : null);
      }
      shown += slice.length;
      const remain = entries.length - shown;
      heading.textContent = name + ' · ' + entries.length +
        (remain > 0 ? `（已显示 ${shown} 条）` : '');
      if (remain > 0) {
        moreBtn.textContent = `显示更多（剩余 ${remain} 条）`;
        if (moreBtn.parentNode !== group) group.append(moreBtn);
      } else if (moreBtn.parentNode === group) {
        moreBtn.remove();
      }
    }
    moreBtn.addEventListener('click', appendNext);
    appendNext();
    hits.append(group);
  }

  async function showContent(query, modules, version, scope, books) {
    try {
      const index = await loadIndex();
      if (version !== generation) return;
      const matches = index.filter(entry => modules.has(entry.module_id))
        .map(entry => ({entry, score: score(entry, query)}))
        .filter(match => match.score > 0).sort((a, b) => b.score - a.score);
      const chapters = [], questions = [];
      for (const {entry} of matches) {
        (entry.kind === 'question' ? questions : chapters).push(entry);
      }
      showGroup('章节', chapters, query);
      showGroup('题目', questions, query);
      jump.hidden = !books || !matches.length;
      hits.hidden = !matches.length;
      result.textContent = scope + ' · ' + (books || matches.length
        ? '书籍 ' + books + ' 本，章节 ' + chapters.length + ' 篇，题目 ' + questions.length + ' 道'
        : '没有匹配的书籍、章节或题目');
    } catch (_) {
      if (version !== generation) return;
      result.textContent = scope + ' · 匹配书籍 ' + books + ' 本，章节与题目索引加载失败。';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = '重试';
      retry.addEventListener('click', apply);
      result.append(retry);
    }
  }

  function apply() {
    const version = ++generation;
    clearTimeout(timer);
    hits.replaceChildren();
    hits.hidden = true;
    jump.hidden = true;
    const inNotes = track === notesTrack.dataset.trackFilter;
    const query = search.value.trim().toLowerCase();
    const selected = [savedOnly ? '已收藏' : track, category].filter(Boolean).join(' · ');
    if (!query || !selected) scopeToggle.checked = false;
    document.getElementById('shelfScopeLabel').hidden = !query || !selected;
    const globalSearch = !!query && !scopeToggle.checked && !savedOnly;
    if (savedOnly) document.getElementById('shelfScopeLabel').hidden = true;
    const modules = new Set();
    let books = 0, noteCount = 0;
    for (const card of publicCards) {
      const inScope = savedOnly ? card.dataset.saved === 'true' : globalSearch || ((!track || card.dataset.track === track) &&
        (!category || card.dataset.category === category));
      if (inScope) {
        for (const id of (card.dataset.searchModules || card.dataset.moduleId || '').split(/\s+/)) {
          if (id) modules.add(id);
        }
      }
      card.hidden = !inScope || !card.dataset.search.includes(query);
      if (!card.hidden) books++;
    }
    for (const card of notes.children) {
      card.hidden = !(inNotes || globalSearch) || !card.dataset.search.includes(query);
      if (!card.hidden) noteCount++;
    }
    notes.hidden = !noteCount;
    notes.style.display = notes.hidden ? 'none' : 'grid';
    books += noteCount;
    document.getElementById('shelfBookHeading').hidden = !query || !books;
    saved.setAttribute('aria-pressed', String(savedOnly));
    document.getElementById('shelfNoBooks').hidden = !savedOnly || !!books || !!query;
    for (const button of [...tracks, ...categories]) {
      const active = button.hasAttribute('data-track-filter')
        ? !savedOnly && button.dataset.trackFilter === track : button.dataset.catFilter === category;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    groups.forEach(group => { group.hidden = group.dataset.trackGroup !== track; });
    chipRow.hidden = !track || inNotes;
    document.getElementById('chipAllCount').textContent = publicCards.filter(card => card.dataset.track === track).length;
    if (picker.dataset.track !== track) {
      picker.dataset.track = track;
      picker.replaceChildren();
      for (const button of categories) {
        if (button.closest('[hidden]')) continue;
        const name = button.dataset.catFilter;
        const count = button.querySelector('.chip-n')?.textContent;
        picker.add(new Option((name || '本类全部') + (count ? ' · ' + count : ''), name));
      }
    }
    picker.value = category;
    if (query) {
      const scope = globalSearch
        ? (selected ? `全书架搜索（可勾选仅搜「${selected}」）` : '全书架搜索')
        : '当前分类 · ' + selected;
      result.textContent = scope + ' · 匹配书籍 ' + books + ' 本';
      if (modules.size) {
        result.textContent += '，正在搜索章节和题目…';
        timer = setTimeout(() => showContent(query, modules, version, scope, books), 180);
      }
    } else {
      result.textContent = (selected || '全书架') + ' · ' + books + ' 本';
    }
    result.hidden = !query && !selected;
    window.__shelfState = { track, cat: category };
    document.dispatchEvent(new Event('shelf-filter-change'));
  }

  tracks.forEach(button => button.addEventListener('click', () => {
    savedOnly = false;
    track = track === button.dataset.trackFilter ? '' : button.dataset.trackFilter;
    category = '';
    if (track && search.value.trim() && window.matchMedia('(max-width:600px)').matches) {
      scopeToggle.checked = true;
    }
    apply();
  }));
  saved.addEventListener('click', async () => {
    try { await window.InterviewForgeGuestAuth.requireUser('查看收藏的书籍'); } catch (_) { return; }
    savedOnly = !savedOnly;
    track = category = '';
    apply();
  });
  document.addEventListener('shelf-saved-change', event => {
    if (event.detail === 'clear') savedOnly = false;
    apply();
  });
  categories.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.catFilter;
    apply();
  }));
  picker.addEventListener('change', () => {
    category = picker.value;
    if (search.value.trim()) scopeToggle.checked = true;
    apply();
  });
  reset.addEventListener('click', () => {
    track = category = '';
    apply();
    tracks[0].focus({preventScroll: true});
  });
  search.addEventListener('input', apply);
  scopeToggle.addEventListener('change', apply);
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape') { search.value = ''; apply(); }
  });
  document.addEventListener('shelf-books-change', event => {
    if (event.detail === 'unavailable' && track === notesTrack.dataset.trackFilter) {
      track = '';
      category = '';
    }
    apply();
  });
  apply();
})();
