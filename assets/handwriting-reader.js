'use strict';

document.querySelector('#question').inert = true;
const languageBar = document.getElementById('forge-lang-bar');
if (languageBar) document.querySelector('.breadcrumb').before(languageBar);
const brandLink = document.querySelector('.site-brand');
if (brandLink && /Hot 100/i.test(brandLink.textContent || '')) {
  brandLink.textContent = 'AI 手写题库';
  brandLink.setAttribute('href', 'index.html');
}

window.handwritingReady.then(ctx => {
  const { $, all, catalog, id, auth, moduleId, read, save, owner, progress, key,
    done, star, toggleStar, matches, suffix, url, link, mark, setMark } = ctx;
  let { online } = ctx;
  const cid = moduleId + ':' + id;
  const historyBox = $('#solutionProgressHistory');
  const ratings = all('[data-review-rating]');
  const due = $('#chapterDue');
  const weak = $('#solutionWeakToggle');
  const favorite = $('#solutionFavoriteToggle');
  const select = $('#solutionProgressMark');

  function showProgress() {
    const current = catalog.findIndex(p => p.number === id);
    function neighbor(selector, item, label) {
      const a = $(selector);
      a.hidden = !item;
      link(a, item && url(item));
      a.textContent = item ? label + ' · ' + item.number + '. ' + item.title : '';
    }
    neighbor('#prev', catalog.slice(0,current).reverse().find(matches), '上一题');
    neighbor('#next', catalog.slice(current + 1).find(matches), '下一题');
    favorite.textContent = star(id) ? '⭐ 已收藏' : '⭐ 收藏';
    favorite.setAttribute('aria-pressed', String(star(id)));
    select.value = mark(id);
    weak.setAttribute('aria-pressed', String(select.value === 'weak'));
    weak.textContent = select.value === 'weak' ? '取消薄弱' : '标记薄弱';
    $('#chapterStatus').textContent = (done(id) ? '已完成 ' + done(id) + ' 轮' : '未完成') +
      (online ? '' : owner === 'guest' ? ' · 本机' : ' · 未同步');
    $('#finish').textContent = done(id) ? '完成复习' : '完成练习';
    const last = progress[cid]?.last_activity_at || read(key('last'));
    historyBox.textContent = '累计完成 ' + done(id) + ' 轮' +
      (last ? ' · 最近练习 ' + new Date(last).toLocaleString() : '');
  }

  let dueRequest = 0;
  async function loadDue() {
    const request = ++dueRequest;
    if (owner === 'guest') {
      due.textContent = '登录后查看复习安排';
      return;
    }
    const next = progress[cid]?.next_due || '—';
    due.textContent = '下次复习：' + next;
    try {
      const res = await auth.request(due.dataset.url, {cache:'no-store'}, '查看复习计划');
      if (!res.ok) return;
      const daily = await res.json();
      const item = daily.contents.find(row => row.content_id === cid);
      if (request === dueRequest) due.textContent = '下次复习：' +
        (item ? item.due_date + (item.due_date < daily.today ? '（已逾期）' : '') : next);
    } catch { /* Keep the last known date while offline. */ }
  }

  async function finish(rating) {
    const controls = [$('#finish'), ...ratings];
    controls.forEach(b => b.disabled = true);
    let message;
    try {
      let rounds = done(id) + 1;
      let next_due;
      if (owner !== 'guest') {
        const res = await auth.request('/api/content/complete', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({module_id:moduleId, content_id:cid, rating})
        }, '记录练习进度');
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || '同步失败');
        rounds = Number(data.rounds || data.round_no || rounds);
        online = true;
        save('forge-ai-handwriting-progress-updated:' + owner, String(Date.now()));
        next_due = data.next_due;
      }
      const last = new Date().toISOString();
      progress[cid] = {rounds, last_activity_at:last, next_due};
      loadDue();
      save(key('last'), last);
      const stored = save(key('rounds'), String(rounds));
      showProgress();
      message = stored || online ? '已记录第 ' + rounds + ' 轮' : '浏览器未允许保存进度';
    } catch (err) { message = err.message || '记录未保存'; }
    finally { controls.forEach(b => b.disabled = false); }
    $('#finishStatus').textContent = message;
    $('#chapterStatus').textContent = message;
  }

  function activate(group,name) {
    for (const b of all('[data-' + group + ']')) {
      const value = b.dataset[group];
      b.classList.toggle('active',value === name);
      b.setAttribute('aria-pressed', String(value === name));
      $('#' + value).hidden = value !== name;
    }
  }
  async function run() {
    const result = $('#result');
    activate('console','result');
    result.textContent = '正在运行…';
    const b = $('#run');
    b.disabled = true;
    try {
      if (location.protocol === 'file:') throw new Error('请通过站点登录后使用沙箱，或复制代码在本机运行。');
      let code = $('#code').value;
      const check = $('#check').checked;
      const samples = $('#examples').textContent;
      if ($('#schema')) {
        code = 'import sqlite3\nconn = sqlite3.connect(":memory:")\nconn.executescript(' +
          JSON.stringify($('#schema').textContent) + ')\nrows = list(conn.execute(' + JSON.stringify(code) + '))\nprint(rows)';
        if (check) code += '\nassert rows == ' + samples + ', "结果与样例不同"';
      } else if (check) {
        code += '\n\n' + samples;
      }
      if (check) code += '\nprint("样例测试通过")\n';
      const res = await auth.request('/api/practice/run',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({language:'python',code,stdin:$('#input').value})
      },'运行代码');
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || '运行服务不可用，请在本地验证。');
      const raw = [data.status, data.stdout, data.stderr, data.error].filter(Boolean).join('\n');
      let hint = '';
      if (/NotImplementedError/.test(raw)) {
        const lineMatches = [...raw.matchAll(/line\s+(\d+)/gi)];
        const where = lineMatches.length ? `（第 ${lineMatches[lineMatches.length - 1][1]} 行）` : '';
        hint = `提示：当前模板尚未实现目标方法${where}，请先在上方代码区补全实现后再运行。\n\n`;
      } else if (!check && !data.stdout && !data.stderr && !data.error) {
        hint = '提示：当前未勾选「运行样例」且代码没有打印输出；可勾选「运行样例」验证方法签名，或在代码末尾添加 print(...)。\n';
      }
      result.textContent = hint + (raw || '运行结束，无标准输出。');
    } catch (e) { result.textContent = e.message || '请检查网络与沙箱状态。'; }
    finally { b.disabled = false; }
  }
  async function copy(text,b) {
    const old = b.textContent;
    try { await navigator.clipboard.writeText(text); b.textContent = '已复制'; }
    catch { b.textContent = '请手动复制'; }
    setTimeout(() => b.textContent = old,1600);
  }
  function reader() {
    const code = $('#code'), initial = code.defaultValue;
    function lines() {
      $('#lines').textContent = Array.from({length:code.value.split('\n').length},(_,i)=>i+1).join('\n');
      $('#lines').scrollTop = code.scrollTop;
    }
    for (const [name,el] of Object.entries({code,notes:$('#notes textarea'),input:$('#input')})) {
      const stored = read(key(name));
      if (stored !== null) el.value = stored;
      el.oninput = () => {
        $('#saved').textContent = save(key(name),el.value) ? '已保存到本机' : '无法保存，请复制备份';
        if (el === code) lines();
      };
    }
    const inputEl = $('#input');
    if (inputEl) {
      const sigs = (code.value.match(/^\s*def\s+([a-zA-Z_]\w*)\([^)]*\)/gm) || []).map(s => s.trim());
      const fnNames = sigs.map(s => (s.match(/def\s+([a-zA-Z_]\w*)/) || [])[1]).filter(Boolean);
      const sigText = sigs.length ? `方法签名：${sigs.join('；')}。` : '';
      inputEl.placeholder = `${sigText}可选：自定义 stdin；勾选「运行样例」时会直接按方法签名执行内置用例`;
      if (!document.getElementById('hwInputHint')) {
        const note = document.createElement('p');
        note.id = 'hwInputHint';
        note.className = 'muted';
        note.style.cssText = 'margin:6px 0 8px;font-size:13px;line-height:1.6';
        const exLines = ($('#examples')?.textContent || '').trim().split('\n').map(l => l.trim()).filter(l => l && !l.startsWith('#'));
        const callLine = exLines.find(l => fnNames.some(fn => l.includes(fn + '(')))
          || exLines.find(l => !/^s\s*=\s*Solution\(\)/.test(l) && !/^import\s|^from\s/.test(l))
          || exLines[0] || '';
        note.textContent = `${sigText}勾选「运行样例」可直接验证内置测试${callLine ? `（输入示例：${callLine.slice(0, 96)}）` : ''}；也可在此填写自定义 stdin。`;
        inputEl.before(note);
      }
    }
    const editorHost = $('#editor');
    if (editorHost && !document.getElementById('hwConstraintRef')) {
      const qItems = Array.from(document.querySelectorAll('#question li, #question p'))
        .map(el => (el.textContent || '').trim())
        .filter(t => /约束|限制|范围|复杂度|精度|要求|注意|eps|O\(|<=|>=|≤|≥/.test(t) && t.length <= 180)
        .slice(0, 4);
      if (qItems.length) {
        const ref = document.createElement('details');
        ref.id = 'hwConstraintRef';
        ref.style.cssText = 'margin:0 0 8px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;font-size:12.5px;background:var(--panel-soft,var(--soft))';
        const sum = document.createElement('summary');
        sum.textContent = '题目约束速览（编辑时对照）';
        sum.style.cssText = 'cursor:pointer;font-weight:600;color:var(--brand)';
        const ul = document.createElement('ul');
        ul.style.cssText = 'margin:6px 0 2px;padding-left:18px;line-height:1.55';
        qItems.forEach(text => {
          const li = document.createElement('li');
          li.textContent = text;
          ul.appendChild(li);
        });
        ref.append(sum, ul);
        editorHost.prepend(ref);
      }
    }
    const questionHead = document.querySelector('#question h1, .reader h1');
    if (questionHead && $('#editor') && !$('#jumpToEditor')) {
      const jump = document.createElement('a');
      jump.id = 'jumpToEditor';
      jump.href = '#editor';
      jump.className = 'pill';
      jump.textContent = '跳到代码编辑区 ↓';
      jump.style.cssText = 'display:inline-flex;align-items:center;margin:8px 0 4px;text-decoration:none;cursor:pointer';
      questionHead.after(jump);
    }
    lines();
    code.onscroll = () => $('#lines').scrollTop = code.scrollTop;
    code.onkeydown = e => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (!$('#run').disabled) run(); }
      if (e.key === 'Tab' && !e.shiftKey) {
        e.preventDefault(); code.setRangeText('    ',code.selectionStart,code.selectionEnd,'end'); code.oninput();
      }
    };
    all('[data-console]').forEach(b => b.onclick = () => activate('console', b.dataset.console));
    $('#copyCode').onclick = e => copy(code.value,e.currentTarget);
    $('#reset').onclick = () => {
      if (code.value !== initial && confirm('恢复初始代码？当前草稿将被替换。')) { code.value = initial; code.oninput(); }
    };

    $('#run').onclick = run;
    $('#finish').onclick = () => finish(3);
    ratings.forEach(b => {
      b.disabled = false;
      b.onclick = () => finish(Number(b.dataset.reviewRating));
    });
    weak.disabled = select.disabled = false;
    favorite.onclick = () => { toggleStar(id); showProgress(); };
    select.onchange = () => { setMark(id, select.value); showProgress(); };
    weak.onclick = () => { setMark(id, mark(id) === 'weak' ? '' : 'weak'); showProgress(); };
    document.addEventListener('keydown', e => {
      if (!e.repeat && !e.altKey && !e.ctrlKey && !e.metaKey && e.key.toLowerCase() === 'm' &&
          !e.target.closest('input,textarea,select,[contenteditable]')) weak.click();
    });
    $('#solutionProgressHistoryButton').onclick = e => {
      historyBox.hidden = !historyBox.hidden;
      e.currentTarget.setAttribute('aria-expanded', String(!historyBox.hidden));
      e.currentTarget.textContent = historyBox.hidden ? '查看练习记录' : '收起练习记录';
    };
    all('a[href="index.html"]').forEach(a => a.href = 'index.html' + suffix());
    all('.sol-nav-item').forEach(a => a.href = a.getAttribute('href') + suffix());
    showProgress();
    loadDue();
  }

  function locate() {
    const hash = location.hash;
    if (!['#editor', '#answer', '#notes'].includes(hash)) return;
    const target = $(hash);
    if (target.matches('details')) {
      target.open = true;
      target.querySelector('textarea').focus({preventScroll:true});
    }
    target.scrollIntoView({block:'start', behavior:'instant'});
  }
  reader();
  $('#question').inert = false;
  window.addEventListener('hashchange', locate);
  all('a[href^="#"]').forEach(a => a.addEventListener('click', () => {
    if (a.hash === location.hash) locate();
  }));
  locate();
});
