(() => {
  'use strict';

  const extra = 'hot200-extra';
  const handwriting = 'ai-handwriting';
  const list = value => Array.isArray(value) ? value : [];
  const label = value => typeof value === 'string' ? value.trim() : '';

  async function read(api, path) {
    try {
      const response = await api(path);
      return response?.ok === true ? response.data : null;
    } catch {
      return null;
    }
  }

  // Only accept the published lesson paths. Never use a URL from user history.
  function lessonPath(moduleId, path) {
    if (typeof path !== 'string' || /[\\%?#<>"'\x00-\x1f]/.test(path)) return false;
    if (moduleId === 'hot100') {
      return /^\/books\/hot100\/03-题解\/[^./][^/]*\/[^/]+\.html$/.test(path);
    }
    return /^\/library\/[a-z0-9-]+\/chapter-\d+\.html$/.test(path)
      && path.startsWith('/library/' + moduleId + '/');
  }

  async function load({ api, dashboard }) {
    const [library, supplement, catalog] = await Promise.all([
      read(api, '/api/library'),
      read(api, '/api/hot200-extra/bootstrap'),
      read(api, '/api/catalog')
    ]);
    const hot200 = supplement?.dashboard;
    const modules = new Map(list(catalog?.modules).map(m => [m?.id, m]));
    const problems = list(catalog?.problems);
    const stats = library?.modules;
    const banks = [];
    const latest = new Map();

    function bank(id, title, url, done, total) {
      if (Number.isSafeInteger(total) && total > 0 &&
          Number.isSafeInteger(done) && done >= 0 && done <= total) {
        banks.push({ id, title, url, done, total });
      }
    }

    // Hot 100 counts distinct ACs by problem. The supplement also credits
    // manual completions, and its library projection alone misses some ACs.
    bank('hot100', 'Hot 100', '/index.html',
      dashboard?.summary?.completed_problems ?? stats?.hot100?.completed,
      stats?.hot100?.total ?? problems.length);
    bank('hot200', 'Hot 200 补充卷', '/library/hot200-extra/index.html',
      hot200?.summary?.completed_problems,
      stats?.[extra]?.total ?? modules.get(extra)?.chapter_count);
    bank(handwriting, 'AI 与工程手写题', '/library/ai-handwriting/index.html',
      stats?.[handwriting]?.completed,
      stats?.[handwriting]?.total ?? modules.get(handwriting)?.chapter_count);

    function record(moduleId, entry, detail, ...dates) {
      const title = label(entry?.title);
      const url = entry?.url;
      if (!title || !lessonPath(moduleId, url)) return;
      for (const value of dates) {
        if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT/.test(value)) continue;
        const time = Date.parse(value);
        if (!Number.isFinite(time)) continue;
        const at = new Date(time).toISOString();
        if (latest.has(url) && latest.get(url).at >= at) continue;
        const kind = ['hot100', extra, handwriting].includes(moduleId) ? '继续刷题' : '继续阅读';
        latest.set(url, { title, url, kind, at, detail });
      }
    }

    for (const problem of problems) {
      if (!Number.isSafeInteger(problem?.id)) continue;
      const state = dashboard?.problems?.[problem.id];
      const key = 'hot100:' + String(problem.id).padStart(4, '0');
      record('hot100', problem, 'Hot 100', state?.last_activity_at,
        state?.last_viewed_at, state?.last_completed_at, state?.last_submitted_at,
        library?.contents?.[key]?.last_activity_at);
    }
    for (const [id, module] of modules) {
      if (typeof id !== 'string' || id === 'hot100') continue;
      for (const chapter of list(module?.chapters)) {
        const key = chapter?.id;
        if (typeof key !== 'string' || !key.startsWith(id + ':')) continue;
        const activity = library?.contents?.[key]?.last_activity_at;
        // Supplement chapter numbers are ordinals, not LeetCode IDs.
        const state = id === extra ? hot200?.problems?.[Number(key.split(':')[1])] : null;
        if (activity || state) {
          record(id, chapter, label(module.title), activity, state?.last_activity_at, state?.last_submitted_at);
        }
      }
    }
    const recent = [...latest.values()].sort((a, b) => b.at.localeCompare(a.at)).slice(0, 6);
    return { recent, banks };
  }

  window.CockpitContinue = { load };
})();
