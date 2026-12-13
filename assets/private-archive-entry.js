/* The public shelf holds no private metadata. Every refresh authorizes on server.
 * To avoid the "项目学习笔记" section flashing in on every navigation, the last
 * good cards are cached in sessionStorage (per browser tab session) and rendered
 * immediately; the server is still asked for authorization on every page load and
 * clears the cache if it answers 401/403/guest. */
(() => {
  const host = document.getElementById('privateTeachingShelf');
  const track = document.getElementById('projectNotesTrack');
  if (!host || !track) return;
  const CACHE_KEY = 'if_private_notes_v1';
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
  function dropCache() {
    try { sessionStorage.removeItem(CACHE_KEY); } catch (_) {}
  }
  function readCache() {
    try {
      const v = sessionStorage.getItem(CACHE_KEY);
      if (!v) return null;
      const a = JSON.parse(v);
      return Array.isArray(a) && a.length ? a : null;
    } catch (_) { return null; }
  }
  function saveCache(books) {
    try { sessionStorage.setItem(CACHE_KEY, JSON.stringify(books)); } catch (_) {}
  }
  function markUnavailable() {
    dropCache();
    clear();
    document.dispatchEvent(new CustomEvent('shelf-books-change', {detail: 'unavailable'}));
  }
  function makeCard(entry) {
    const card = document.createElement('article');
    card.className = 'module-card';
    card.dataset.search = (entry.title + ' ' + entry.description).toLowerCase();
    const head = document.createElement('div');
    head.className = 'card-head';
    const icon = document.createElement('span');
    icon.className = 'module-icon';
    icon.setAttribute('aria-hidden', 'true');
    icon.textContent = '◇';
    icon.style.cssText = 'color:var(--brand);background:var(--brand-soft)';
    const title = document.createElement('h2');
    const link = document.createElement('a');
    link.href = entry.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = entry.title;
    title.append(link);
    head.append(icon, title);
    const description = document.createElement('p');
    description.className = 'module-meta';
    description.textContent = entry.description;
    const action = link.cloneNode(false);
    action.className = 'module-link';
    action.textContent = '进入学习 →';
    card.append(head, description, action);
    return card;
  }
  function showCards(books) {
    host.hidden = false;
    host.style.display = '';
    host.replaceChildren(...books.map(makeCard));
    host.setAttribute('aria-label', '项目学习笔记');
    track.hidden = false;
    track.style.display = '';
  }
  async function refresh(background) {
    if (background === true && pending) return;
    if (background !== true && !snapshot) clear();
    if (document.visibilityState === 'hidden') return;
    const version = generation;
    const controller = new AbortController();
    pending = controller;
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch('/api/private-archive-status', {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal
      });
      if (version !== generation) return;
      if (response.status === 401 || response.status === 403) {
        markUnavailable();
        return;
      }
      if (!response.ok) throw new Error();
      const status = await response.json();
      if (version !== generation) return;
      const entries = Array.isArray(status.entries) ? status.entries : (status.available ? [status.entry] : []);
      const permitted = new Set(['/api/private-archive/index.html', '/library/development-history/index.html',
        '/library/voltedu-study/index.html', '/library/agenthub-study/index.html',
        '/library/interview-qa-study/index.html']);
      const books = entries.filter(entry => entry && permitted.delete(entry.url) &&
        typeof entry.title === 'string' && typeof entry.description === 'string');
      if (!books.length) {
        markUnavailable();
        return;
      }
      const next = JSON.stringify(books);
      if (snapshot === next) return;
      snapshot = next;
      saveCache(books);
      showCards(books);
      document.dispatchEvent(new CustomEvent('shelf-books-change'));
    } catch (_) {
      if (version !== generation) return;
      if (!snapshot) markUnavailable();
    } finally {
      clearTimeout(timeout);
      if (pending === controller) pending = null;
    }
  }

  // Render the cached cards synchronously so the section is already present on
  // arrival (no re-appearing on every navigation). Authorization is still
  // re-checked below; a definitive guest/logout answer clears it.
  const cached = readCache();
  if (cached) { snapshot = JSON.stringify(cached); showCards(cached); }

  document.addEventListener('interviewforge:auth-change', event => {
    const detail = event.detail || {};
    if (detail.status === 'authenticated') { refresh(true); return; }
    // Only clear on a definitive guest/error answer; "checking" must not wipe the
    // cached render, otherwise the section would flash again on load.
    if (detail.status === 'guest' || detail.status === 'error') markUnavailable();
  });
  addEventListener('storage', () => refresh(true));
  addEventListener('focus', () => refresh(true));
  addEventListener('pageshow', () => refresh(true));
  addEventListener('pagehide', clear);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'hidden') refresh(true);
  });
  setInterval(() => refresh(true), 30000);
  refresh();
})();
