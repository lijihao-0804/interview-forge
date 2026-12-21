(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const all = s => Array.from(document.querySelectorAll(s));
  const catalog = JSON.parse($('#questions').textContent);
  const id = Number(document.body.dataset.problem);
  const params = new URLSearchParams(location.search);
  const auth = window.InterviewForgeGuestAuth;
  const moduleId = 'ai-handwriting';
  const read = key => {
    try { return localStorage.getItem(key); } catch { return null; }
  };
  const save = (key, data) => {
    try { localStorage.setItem(key, data); return true; } catch { return false; }
  };
  const button = (text, label, click) => {
    const el = document.createElement('button');
    el.textContent = text;
    el.ariaLabel = label;
    el.addEventListener('click', click);
    return el;
  };
  let owner = 'guest', online = false, progress = {};
  const key = (name, number = id) => 'if-hand:v1:' + owner + ':' + name + ':' + number;
  const done = number => Number(progress[moduleId + ':' + number]?.rounds || read(key('rounds', number)) || 0);
  const star = n => read(key('star', n)) === '1';
  const toggleStar = n => save(key('star', n), star(n) ? '0' : '1');
  function matches(p) {
    const t = params.get('track'), status = params.get('status');
    return (!t || p.track === 'both' || p.track === t)
      && (!params.get('category') || p.category === params.get('category'))
      && (!params.get('tier') || p.priority === params.get('tier'))
      && (!params.get('difficulty') || p.difficulty === params.get('difficulty'))
      && (!status || (status === 'star' ? star(p.number) : !!done(p.number) === (status === 'done')))
      && [p.number,p.title,p.category].join(' ').toLowerCase().includes((params.get('q') || '').trim().toLowerCase());
  }
  const suffix = () => params.size ? '?' + params.toString() : '';
  const url = p => p.filename + suffix();
  const link = (a, href) => {
    if (href) a.href = href;
    else a.removeAttribute('href');
    a.setAttribute('aria-disabled', String(!href));
  };
  function list() {
    const results = catalog.filter(matches);
    all('[data-track],[data-cat]').forEach(b => {
      const selected = b.hasAttribute('data-track') ? b.dataset.track === (params.get('track') || '') : b.dataset.cat === (params.get('category') || '');
      b.setAttribute('aria-pressed', String(selected));
    });
    const rows = $('#rows');
    rows.replaceChildren();
    $('#total').textContent = results.length + ' 题';
    const size = results.filter(p => done(p.number)).length;
    $('#count').textContent = size + ' / ' + results.length;
    $('#meter').max = results.length || 1;
    $('#meter').value = size;
    $('#levels').replaceChildren(...['简单','中等','困难'].map(d => {
      const group = results.filter(p => p.difficulty === d);
      const el = document.createElement('span');
      el.className = 'd' + d;
      el.textContent = d + ' ' + group.filter(p => done(p.number)).length + '/' + group.length;
      return el;
    }));
    $('#sync').textContent = online ? '进度已与书架同步' : owner === 'guest' ? '游客进度仅在本机保存' : '书架暂时无法同步';
    const next = results.find(p => !done(p.number)) || results[0];
    link($('#start'), next && url(next));
    $('#start').textContent = size && size < results.length ? '继续练习' : '开始练习';
    $('#random').disabled = !results.length;
    $('#random').onclick = () => { location.href = url(results[Math.floor(Math.random() * results.length)]); };
    if (!results.length) rows.textContent = '当前筛选下没有题目，试试重置筛选。';
    for (const p of results) {
      const a = document.createElement('a');
      a.href = url(p);
      a.className = 'row';
      const cells = [done(p.number) ? '✓' : '○',p.number + '. ' + p.title,p.category,p.difficulty,p.priority];
      for (const [i,value] of cells.entries()) {
        const el = document.createElement('span');
        el.textContent = value;
        if (i === 0) {
          el.className = done(p.number) ? 'solved' : 'muted';
          el.ariaLabel = done(p.number) ? '已完成' : '未完成';
        }
        if (i === 3) el.className = 'd' + value;
        if (i === 4) el.className = 'tier ' + value;
        a.append(el);
      }
      const row = document.createElement('div');
      row.className = 'item';
      const fav = button(star(p.number) ? '★' : '☆', '收藏 ' + p.title, () => {
        toggleStar(p.number);
        list();
      });
      fav.setAttribute('aria-pressed', String(star(p.number)));
      row.append(a,fav);
      rows.append(row);
    }
  }
  function dashboard() {
    function refresh() {
      for (const [k,s] of Object.entries({tier:'#tier', difficulty:'#difficulty',status:'#status',q:'#search'})) {
        $(s).value = params.get(k) || '';
      }
      list();
    }
    function change(k,v) {
      if (v) params.set(k,v); else params.delete(k);
      try { history.replaceState(null,'',location.pathname + suffix()); } catch {}
      list();
    }
    all('[data-track]').forEach(b => b.onclick = () => change('track',b.dataset.track));
    all('[data-cat]').forEach(b => b.onclick = () => change('category',b.dataset.cat));
    all('.filters select').forEach(el => el.onchange = () => change(el.id,el.value));
    $('#search').oninput = e => change('q',e.target.value);
    $('#clear').onclick = () => {
      for (const k of [...params.keys()]) params.delete(k);
      change('q','');
      refresh();
    };
    refresh();
  }
  function showProgress() {
    const current = catalog.findIndex(p => p.number === id);
    const prev = catalog.slice(0,current).reverse().find(matches);
    const next = catalog.slice(current + 1).find(matches);
    link($('#prev'), prev && url(prev));
    link($('#next'), next && url(next));
    all('[data-back]').forEach(a => a.href = 'index.html' + suffix());
    $('#star').textContent = star(id) ? '★' : '☆';
    $('#star').setAttribute('aria-pressed', String(star(id)));
    $('#chapterStatus').textContent = (done(id) ? '✓ 已完成 ' + done(id) + ' 轮' : '未完成') +
        (online ? '' : owner === 'guest' ? ' · 本机' : ' · 未同步');
    $('#finish').textContent = done(id) ? '完成复习' : '完成练习';
  }
  async function finish() {
    const b = $('#finish');
    b.disabled = true;
    try {
      let rounds = done(id) + 1;
      if (owner !== 'guest') {
        const res = await auth.request('/api/content/complete',{
          method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({module_id:moduleId,content_id:moduleId + ':' + id,rating:3})
        },'记录练习进度');
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || '同步失败');
        rounds = Number(data.rounds || data.round_no || rounds);
        online = true;
      }
      progress[moduleId + ':' + id] = {rounds};
      const stored = save(key('rounds'),String(rounds));
      showProgress();
      if (!stored && !online) $('#chapterStatus').textContent = '浏览器未允许保存进度';
      if (online) save('forge-ai-handwriting-progress-updated:' + owner,String(Date.now()));
    } catch (err) { $('#chapterStatus').textContent = err.message || '记录未保存'; }
    finally { b.disabled = false; }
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
      result.textContent = [data.status, data.stdout, data.stderr, data.error].filter(Boolean).join('\n') || '运行结束，无标准输出。';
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
    lines();
    code.onscroll = () => $('#lines').scrollTop = code.scrollTop;
    code.onkeydown = e => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (!$('#run').disabled) run(); }
      if (e.key === 'Tab' && !e.shiftKey) {
        e.preventDefault(); code.setRangeText('    ',code.selectionStart,code.selectionEnd,'end'); code.oninput();
      }
    };
    for (const group of ['tab','console']) all('[data-' + group + ']').forEach(b => {
      b.onclick = () => { activate(group,b.dataset[group]); if (group === 'tab') $('.copy').scrollTop = 0; };
    });
    $('#copyCode').onclick = e => copy(code.value,e.currentTarget);
    $('#reset').onclick = () => {
      if (code.value !== initial && confirm('恢复初始代码？当前草稿将被替换。')) { code.value = initial; code.oninput(); }
    };
    all('#answer .codehilite').forEach(block => {
      const b = button('复制代码','复制参考代码',() => copy(block.querySelector('code').textContent,b));
      block.prepend(b);
    });
    $('#run').onclick = run;
    $('#finish').onclick = finish;
    $('#star').onclick = () => { toggleStar(id); showProgress(); };
    showProgress();
  }
  async function init() {
    if (id) $('.panes').inert = true;
    if (location.protocol !== 'file:' && auth) {
      const state = await auth.ready().catch(() => null);
      if (state?.status === 'authenticated' && state.user) {
        owner = 'user:' + (state.user.username || state.user.id);
        try {
          const res = await auth.request('/api/library',{cache:'no-store'},'读取进度');
          if (res.ok) { progress = (await res.json()).contents || {}; online = true; }
        } catch {}
      }
    }
    if (id) {
      reader();
      $('.panes').inert = false;
    } else dashboard();
  }
  init();
  window.addEventListener('pageshow',e => { if (e.persisted) location.reload(); });
})();
