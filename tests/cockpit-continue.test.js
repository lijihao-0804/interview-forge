const test = require('node:test');
const assert = require('node:assert/strict');
const manifest = require('../library/manifest.json');
global.window = {};
require('../assets/cockpit-continue.js');
const { load } = window.CockpitContinue;

const modules = manifest.modules.map(m => ({
  ...m, chapter_count: m.chapters.length,
  chapters: m.chapters.map(c => ({ ...c, url: '/library/' + c.url }))
}));
const problems = modules.find(m => m.id === 'hot100').chapters.map(c => ({
  ...c, id: Number(c.id.split(':')[1]), url: c.url.replace('/library/../', '/')
}));
const catalog = { problems, modules };
const event = last_activity_at => ({ last_activity_at });
const at = '2026-02-02T04:00:00Z';

test('merges account activity by instant and uses the correct completion projections', async () => {
  const calls = [];
  const library = {
    modules: { 'ai-handwriting': { completed: 2 }, 'hot200-extra': { completed: 0 } },
    contents: {
      'hot200-extra:0186': event(at), 'hot100:0001': event(at),
      'ai-handwriting:9001': event('2026-02-02T12:30:00+08:00'),
      'jvm:01': event('2026-02-02T05:00:00Z'), 'jvm:02': event('invalid')
    }
  };
  const data = {
    '/api/catalog': catalog, '/api/library': library,
    '/api/hot200-extra/bootstrap': { dashboard: {
      problems: { 186: event('2026-02-02T07:00:00Z') }, summary: { completed_problems: 1 }
    } }
  };
  const api = async path => { calls.push(path); return { ok: true, data: data[path] }; };
  const dashboard = { summary: { completed_problems: 3, total_rounds: 0 },
    problems: { 1: { last_submitted_at: '2026-02-02T06:00:00Z' } } };
  const { recent, banks } = await load({ api, dashboard });
  assert.deepEqual(calls.sort(), Object.keys(data).sort());
  assert.deepEqual(banks.map(b => [b.id, b.done, b.total]), [
    ['hot100', 3, 121], ['hot200', 1, 100], ['ai-handwriting', 2, 36]
  ]);
  assert.deepEqual(recent.map(r => r.url), [
    '/library/hot200-extra/chapter-01.html', problems.find(p => p.id === 1).url,
    '/library/jvm/chapter-01.html', '/library/ai-handwriting/chapter-9001.html'
  ]);
  assert.equal(recent[2].kind, '继续阅读');
  assert.equal(recent[3].at, '2026-02-02T04:30:00.000Z');
});

test('isolates failed reads, limits results and accepts published filenames with spaces', async () => {
  const api = async path => {
    if (path === '/api/catalog') return { ok: true, data: catalog };
    throw Error('offline');
  };
  const dashboard = { summary: { completed_problems: 0 }, problems: { 560: event(at) } };
  const result = await load({ api, dashboard });
  assert.equal(result.banks.length, 1);
  assert.equal(result.banks[0].done, 0);
  assert.match(result.recent[0].url, /0560-和为 K/);
  dashboard.problems = Object.fromEntries(problems.map(p => [p.id, event(at)]));
  assert.equal((await load({ api, dashboard })).recent.length, 6);
  assert.deepEqual(await load({ api: async () => ({ ok: false }) }), { recent: [], banks: [] });
});

test('rejects unsafe URLs and does not infer a supplement count from library events', async () => {
  const urls = ['//evil.test', 'javascript:alert(1)', '/library/jvm/../admin.html',
    '/library/jvm/chapter-01.html?redirect=bad', '/\\evil.test'];
  const chapters = urls.map((url, i) => ({ url, id: 'jvm:' + i, title: 'chapter' }));
  const library = { contents: Object.fromEntries(chapters.map(c => [c.id, event(at)])),
    modules: { 'hot200-extra': { total: 100, completed: 9 } } };
  const api = async path => ({ ok: true, data: path === '/api/catalog'
    ? { modules: [{ id: 'jvm', chapters }] } : path === '/api/library' ? library : null });
  assert.deepEqual(await load({ api }), { recent: [], banks: [] });
});
