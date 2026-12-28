/* Only display a current server-authorized response in this visible document. */
(() => {
  const host = document.getElementById('privateTeachingShelf');
  const track = document.getElementById('projectNotesTrack');
  if (!host || !track) return;
  let generation = 0;
  let pending;
  let snapshot;

  function clear() {
    generation++;
    if (pending) pending.abort();
    pending = null;
    snapshot = null;
    track.hidden = true;
    track.style.display = 'none';
    host.hidden = true;
    host.style.display = 'none';
    host.replaceChildren();
    host.removeAttribute('aria-label');
  }
  function markUnavailable() {
    clear();
    document.dispatchEvent(new CustomEvent('shelf-books-change', {detail: 'unavailable'}));
  }
  function makeCard(entry, plate) {
    const card = document.createElement('article');
    card.className = 'module-card';
    card.dataset.search = (entry.title + ' ' + entry.description).toLowerCase();
    const head = document.createElement('div');
    head.className = 'card-head';
    const title = document.createElement('h2');
    const link = document.createElement('a');
    link.href = entry.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = entry.title;
    title.append(link);
    head.append(title);
    const description = document.createElement('p');
    description.className = 'module-meta';
    description.textContent = entry.description;
    const action = link.cloneNode(false);
    action.className = 'module-link';
    action.setAttribute('aria-label', entry.title);
    action.tabIndex = -1;
    const cover = document.createElement('span');
    cover.className = 'book-jacket plate-' + plate;
    cover.setAttribute('aria-hidden', 'true');
    const art = document.createElement('img');
    art.src = 'assets/covers/plate-' + plate + '.svg';
    art.alt = '';
    const label = document.createElement('span');
    label.className = 'jacket-type';
    label.textContent = 'IF　/　个人书架';
    const name = document.createElement('b');
    name.textContent = entry.title;
    label.append(name);
    cover.append(art, label);
    action.append(cover);
    const info = document.createElement('div');
    info.className = 'book-info';
    info.append(head, description);
    card.append(action, info);
    return card;
  }
  function showCards(books, plates) {
    host.hidden = false;
    host.style.display = '';
    host.replaceChildren(...books.map(entry => makeCard(entry, plates.indexOf(entry.url) + 1)));
    host.setAttribute('aria-label', '项目学习笔记');
    track.hidden = false;
    track.style.display = '';
  }
  function canDisplay() {
    const state = globalThis.InterviewForgeAuth?.getState?.();
    return document.visibilityState !== 'hidden' && (!state || state.status === 'authenticated');
  }
  async function refresh() {
    if (!canDisplay()) { clear(); return; }
    if (pending) return;
    const version = generation;
    const controller = new AbortController();
    pending = controller;
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch('/api/private-archive-status', {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal
      });
      if (version !== generation) return;
      if (!response.ok) throw new Error();
      const status = await response.json();
      if (version !== generation) return;
      if (!canDisplay() || controller.signal.aborted) { markUnavailable(); return; }
      const entries = Array.isArray(status.entries) ? status.entries : (status.available ? [status.entry] : []);
      const plates = ['/api/private-archive/index.html', '/library/development-history/index.html',
        '/library/voltedu-study/index.html', '/library/agenthub-study/index.html',
        '/library/interview-qa-study/index.html'];
      const permitted = new Set(plates);
      const books = entries.filter(entry => entry && permitted.delete(entry.url) &&
        typeof entry.title === 'string' && typeof entry.description === 'string');
      if (!books.length) {
        markUnavailable();
        return;
      }
      const next = JSON.stringify(books);
      if (snapshot === next) return;
      snapshot = next;
      showCards(books, plates);
      document.dispatchEvent(new CustomEvent('shelf-books-change'));
    } catch (_) {
      if (version !== generation) return;
      markUnavailable();
    } finally {
      clearTimeout(timeout);
      if (pending === controller) pending = null;
    }
  }

  function reauthorize() {
    clear();
    refresh();
  }
  document.addEventListener('interviewforge:auth-change', event => {
    if (event.detail?.status === 'authenticated') reauthorize();
    else markUnavailable();
  });
  addEventListener('storage', event => {
    if (!event?.key || event.key === 'forge.auth.snapshot.v1') reauthorize();
  });
  addEventListener('focus', refresh);
  addEventListener('pageshow', refresh);
  addEventListener('pagehide', clear);
  document.addEventListener('visibilitychange', reauthorize);
  setInterval(refresh, 30000);
  reauthorize();
})();
