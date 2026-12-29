const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const manifest = require('../library/manifest.json');

global.window = {};
require('../assets/learning-record.js');
const { problemKey, normalizeHot100Path } = window.InterviewForgeLearningRecord;

const manifestUrl = 'https://study.test/library/manifest.json';
const route128 = '/books/hot100/03-题解/01-哈希表/0128-最长连续序列.html';
const route49 = '/books/hot100/03-题解/01-哈希表/0049-字母异位词分组.html';

test('resolves current manifest routes from the library manifest location', () => {
  const hot100 = manifest.modules.find(module => module.id === 'hot100');
  const chapter = id => hot100.chapters.find(item => item.id === id);
  assert.equal(normalizeHot100Path(chapter('hot100:0128').url, manifestUrl), route128);
  assert.equal(normalizeHot100Path(chapter('hot100:0049').url, manifestUrl), route49);
});

test('normalizes legacy stored book routes without changing other paths', () => {
  assert.equal(normalizeHot100Path('/pages/books/hot100/03-题解/01-哈希表/0049-字母异位词分组.html?from=history#notes', manifestUrl),
    route49 + '?from=history#notes');
  assert.equal(normalizeHot100Path('books/hot100/03-题解/01-哈希表/0128-最长连续序列.html', manifestUrl), route128);
  assert.equal(normalizeHot100Path('/books/hot100/03-%E9%A2%98%E8%A7%A3/01-%E5%93%88%E5%B8%8C%E8%A1%A8/0128-%E6%9C%80%E9%95%BF%E8%BF%9E%E7%BB%AD%E5%BA%8F%E5%88%97.html', manifestUrl), route128);
  assert.equal(normalizeHot100Path('/books/hot100/%252e%252e/admin.html', manifestUrl), '');
  assert.equal(normalizeHot100Path('/library/jvm/chapter-01.html', manifestUrl), '');
  assert.equal(normalizeHot100Path('https://other.test/books/hot100/03-题解/a/b.html', manifestUrl), '');
  assert.equal(normalizeHot100Path('javascript:alert(1)', manifestUrl), '');
});

test('matches current and legacy stored problem identifiers', () => {
  assert.equal(problemKey(128), 'hot100:0128');
  assert.equal(problemKey('49'), 'hot100:0049');
  assert.equal(problemKey('hot100:0049'), 'hot100:0049');
  assert.equal(problemKey('unknown'), '');
});

test('history page loads the shared resolver and no longer strips parent segments', () => {
  const source = fs.readFileSync(path.join(__dirname, '..', 'pages', 'history.html'), 'utf8');
  assert.match(source, /assets\/learning-record\.js\?v=1/);
  assert.doesNotMatch(source, /chapter\.url\.replace/);
});
