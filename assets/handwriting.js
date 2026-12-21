(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const all = s => Array.from(document.querySelectorAll(s));
  const catalog = JSON.parse($('#questions').textContent);
  const id = Number(document.body.dataset.problem || 0);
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
  const info = n => progress[moduleId + ':' + n] || {};
  const done = n => Number(info(n).rounds ?? read(key('rounds', n)) ?? 0);
  const star = n => read(key('star', n)) === '1';
  const toggleStar = n => save(key('star', n), star(n) ? '0' : '1');
  const marks = {mastered:'已掌握',reviewing:'复习中',weak:'薄弱'};
  const mark = n => read(key('mark', n)) || '';
  const setMark = (n, value) => save(key('mark', n), value);
  const today = new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
  const due = n => !!info(n).next_due && info(n).next_due <= today;
  const levels = ['简单','中等','困难'];
  const tracks = {dev:'开发',algo:'算法',both:'通用'};
  const topics = [...new Set(catalog.map(p => p.category))];
  const order = new Map(catalog.map((p,i) => [p.number,i]));
  function sortCatalog() {
    catalog.sort((a,b) => order.get(a.number) - order.get(b.number));
    const sort = params.get('sort');
    if (sort === 'topic') catalog.sort((a,b) => topics.indexOf(a.category) - topics.indexOf(b.category));
    if (sort === 'number') catalog.sort((a,b) => a.number - b.number);
    if (sort === 'difficulty') catalog.sort((a,b) => levels.indexOf(a.difficulty) - levels.indexOf(b.difficulty) || a.number - b.number);
  }
  sortCatalog();

  function matches(p) {
    const t = params.get('track'), status = params.get('status'), n = p.number;
    const states = {star:star(n),open:!done(n),done:!!done(n),due:due(n),[mark(n)]:true};
    return (!t || p.track === 'both' || p.track === t)
      && (!params.get('category') || p.category === params.get('category'))
      && (!params.get('tier') || p.priority === params.get('tier'))
      && (!params.get('difficulty') || p.difficulty === params.get('difficulty'))
      && (!status || states[status])
      && [n,p.title,p.category,p.method].join(' ').toLowerCase().includes((params.get('q') || '').trim().toLowerCase());
  }
  const suffix = () => params.size ? '?' + params.toString() : '';
  const url = p => p.filename + suffix();
  const link = (a, href) => {
    if (href) a.href = href;
    else a.removeAttribute('href');
    a.setAttribute('aria-disabled', String(!href));
  };
  async function syncProgress() {
    try {
      const res = await auth.request('/api/library',{cache:'no-store'},'读取进度');
      if (res.ok) {
        Object.assign(progress, (await res.json()).contents || {});
        online = true;
      } else online = false;
    } catch { online = false; }
  }
  window.handwritingReady = (async () => {
    if (location.protocol !== 'file:' && auth) {
      const state = await auth.ready().catch(() => null);
      if (state?.status === 'authenticated' && state.user) {
        owner = 'user:' + (state.user.username || state.user.id);
        await syncProgress();
      }
    }
    if (id) save(key('last',0),String(id));
    return {$,all,catalog,id,params,auth,moduleId,read,save,button,owner,online,progress,
            key,done,star,toggleStar,matches,suffix,url,link,mark,setMark};
  })();
  window.addEventListener('pageshow', e => { if (e.persisted) location.reload(); });
  if (id) return;

  const grid = $('#grid');
  const pageSize = 24;
  let limit = params.get('all') ? catalog.length : pageSize;
  const filters = {q:$('#search'),difficulty:$('#difficulty'),category:$('#category'),
                   track:$('#track'),tier:$('#tier'),status:$('#status'),sort:$('#sortOrder')};
  function openLink(a,p,hash='') {
    a.href = url(p) + hash;
    a.dataset.navigationPolicy = 'user-preference';
    a.dataset.problemId = p.number;
    return a;
  }
  function label(text,cls,tag='span') {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = text;
    return el;
  }
  function card(p) {
    const n = p.number, rounds = done(n);
    const el = document.createElement('article');
    el.className = 'card';
    el.classList.toggle('public', !online);
    el.classList.toggle('studied', !!rounds);
    el.classList.toggle('due', due(n));
    el.classList.toggle('overdue', due(n) && info(n).next_due < today);
    el.innerHTML = `<div class="card-head"><h3><a><span class="problem-number"></span></a></h3></div>
      <div class="meta"></div><div class="method"></div>
      <div class="practice-links"><a>查看题解</a><a>动手练习</a></div>`;
    const head = el.querySelector('.card-head');
    head.querySelector('.problem-number').textContent = n + '.';
    openLink(head.querySelector('a'),p).append(' ' + p.title);
    if (online || rounds) head.append(label(rounds + ' 轮','round-count'));
    else {
      const arrow = label('','entry-jump');
      arrow.ariaHidden = 'true';
      head.append(arrow);
    }
    const meta = el.querySelector('.meta');
    meta.append(label(p.category,'pill'),label(p.difficulty,'difficulty-' + p.difficulty),
                label(p.priority,'muted'),label(tracks[p.track],'muted'));
    if (marks[mark(n)]) meta.append(label(marks[mark(n)],'mark-pill ' + mark(n)));
    if (due(n)) meta.append(label('待复习','due-pill'));
    el.querySelector('.method').textContent = p.method;
    const links = el.querySelector('.practice-links');
    openLink(links.children[0],p,'#answer');
    openLink(links.children[1],p,'#editor');
    const fav = button(star(n) ? '★ 已收藏' : '☆ 收藏', '收藏 ' + p.title, () => {
      toggleStar(n);
      render();
      (grid.querySelector(`[data-star="${n}"]`) || filters.status).focus({preventScroll:true});
    });
    fav.className = 'weak-clear';
    fav.dataset.star = n;
    fav.setAttribute('aria-pressed', String(star(n)));
    links.append(fav);
    if (online) {
      const actions = label('','card-actions','div');
      const last = info(n).last_activity_at;
      actions.append(label(last ? '最近学习 ' + InterviewForgeTime.formatDateTime(last) : '尚无记录','last-study'));
      const select = document.createElement('select');
      select.className = 'mark-select';
      select.ariaLabel = '设置题目状态 ' + p.title;
      select.add(new Option('无标记',''));
      for (const [k,v] of Object.entries(marks)) select.add(new Option(v,k));
      select.value = mark(n);
      select.onchange = () => { setMark(n,select.value); render(); };
      actions.append(select);
      el.append(actions);
    }
    return el;
  }

  function resume() {
    const p = catalog.find(q => q.number === Number(read(key('last'))));
    $('#resumeStrip').hidden = !p;
    if (p) {
      const a = $('#resumeProblem');
      a.href = matches(p) ? url(p) : p.filename;
      a.textContent = `继续阅读：${p.number}. ${p.title} →`;
    }
  }
  function plan(results) {
    const pool = results.slice();
    pool.sort((a,b) => {
      const rank = n => due(n) ? 0 : mark(n) === 'weak' ? 1 : !done(n) ? 2 : 3;
      return rank(a.number) - rank(b.number);
    });
    function pick(randomize) {
      const picks = pool.slice();
      if (randomize) {
        for (let i = picks.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [picks[i],picks[j]] = [picks[j],picks[i]];
        }
      }
      const items = picks.slice(0,3).map(p => {
        const row = label('','plan-item','div');
        const reason = due(p.number) ? '待复习' : mark(p.number) === 'weak' ? '薄弱' : done(p.number) ? '复习' : '新题';
        row.append(openLink(label(p.number + '. ' + p.title,'','a'),p),label(p.priority,'pill'),label(reason,'plan-reason'));
        return row;
      });
      $('#pickCard').replaceChildren(...items.length ? items : [label('当前筛选下没有题目。','review-empty')]);
    }
    $('#pickAgain').disabled = pool.length < 2;
    $('#pickAgain').onclick = () => pick(true);
    pick(false);
  }
  function study(results) {
    const completed = results.filter(p => done(p.number)).length;
    const summary = `已完成 ${completed} / ${results.length} 题`;
    const detail = levels.map(d => {
      const group = results.filter(p => p.difficulty === d);
      return group.filter(p => done(p.number)).length + ' / ' + group.length;
    });
    $('#catalogProgress').hidden = !results.length || (!online && !completed);
    $('#catalogProgressSummary').textContent = [summary,...detail.map((s,i) => levels[i] + ' ' + s)].join(' · ');
    if (!online) return;
    const pending = results.filter(p => due(p.number)).sort((a,b) => info(a.number).next_due.localeCompare(info(b.number).next_due));
    $('#rounds').textContent = results.reduce((s,p) => s + done(p.number),0) + ' 轮';
    $('#dueCount').textContent = '今日待复习 ' + pending.length + ' 题';
    $('#completedCount').textContent = completed;
    $('#progressText').textContent = completed + ' / ' + results.length;
    $('#progressBar').setAttribute('aria-valuemax',String(results.length || 1));
    $('#progressBar').setAttribute('aria-valuenow',String(completed));
    $('#progress').style.width = 100 * completed / (results.length || 1) + '%';
    detail.forEach((s,i) => $('#level' + i).textContent = s);
    $('.stats').setAttribute('aria-busy','false');
    $('#reviewSummary').textContent = pending.length + ' 题待复习';
    const review = pending.map(p => {
      const date = info(p.number).next_due;
      const row = label('',date < today ? 'review-item due-overdue' : 'review-item','div');
      row.append(openLink(label(p.number + '. ' + p.title,'','a'),p),label(date < today ? '逾期 ' + date : '今日','due-badge'));
      return row;
    });
    $('#reviewList').replaceChildren(...review.length ? review : [label('今日没有到期的题目。','review-empty')]);
    plan(results);
    const weak = results.filter(p => mark(p.number) === 'weak').map(p => {
      const row = document.createElement('li');
      const clear = button('清除标记','清除薄弱标记 ' + p.title,() => { setMark(p.number,''); render(); });
      clear.className = 'weak-clear';
      row.append(openLink(label(p.number + '. ' + p.title,'','a'),p),clear);
      return row;
    });
    $('#weakList').replaceChildren(...weak.length ? weak : [label('还没有标为薄弱的题目。','history-empty','li')]);
  }
  function render() {
    const results = catalog.filter(matches);
    const shown = results.slice(0,limit);
    const active = Object.keys(filters).some(k => k !== 'sort' && params.get(k));
    const next = results.find(p => !done(p.number)) || results[0];
    const start = $('.hero-cta');
    start.textContent = next ? (next === results[0] ? '开始练习' : '继续练习') : '浏览题目';
    start.href = next ? url(next) : '#problemGrid';
    $('#random').disabled = !results.length;
    $('#random').onclick = () => { location.href = url(results[Math.floor(Math.random() * results.length)]); };
    $('#resultCount').textContent = active ? `筛选结果 ${results.length} 道` : `共 ${results.length} 道题`;
    $('#resetFilters').hidden = !active;
    $('#filterSummary').textContent = active ? '已筛选' : filters.sort.selectedOptions[0].textContent;
    $('#empty').hidden = !!shown.length;
    $('#catalogPagination').hidden = !shown.length;
    $('#visibleCount').textContent = `已显示 ${shown.length} / ${results.length} 道`;
    $('#showAll').hidden = $('#loadMore').hidden = shown.length >= results.length;
    $('#loadMore').textContent = '再显示 ' + Math.min(pageSize,results.length - shown.length) + ' 道';
    grid.replaceChildren(...shown.map(card));
    resume();
    study(results);
  }
  function update() {
    for (const [k,field] of Object.entries(filters)) {
      if (field.value) params.set(k,field.value);
      else params.delete(k);
    }
    if (limit > pageSize) params.set('all','1'); else params.delete('all');
    try { history.replaceState(history.state,'',location.pathname + suffix() + location.hash); } catch {}
    sortCatalog();
    render();
  }
  function view(compact) {
    grid.classList.toggle('is-compact',compact);
    $('#cardView').setAttribute('aria-pressed', String(!compact));
    $('#compactView').setAttribute('aria-pressed', String(compact));
    save('forge-catalog-view',compact ? 'list' : 'cards');
  }
  function setup() {
    topics.forEach(t => filters.category.add(new Option(t,t)));
    for (const [k,field] of Object.entries(filters)) {
      field.value = params.get(k) || '';
      if (field.selectedIndex === -1) field.selectedIndex = 0;
      field.addEventListener(k === 'q' ? 'input' : 'change',() => { limit = pageSize; update(); });
    }
    $('#resetFilters').onclick = $('#emptyReset').onclick = () => {
      Object.values(filters).forEach(f => f.value = '');
      limit = pageSize;
      update();
      filters.q.focus({preventScroll:true});
    };
    $('#loadMore').onclick = $('#showAll').onclick = e => {
      const previous = limit;
      limit = e.currentTarget.id === 'showAll' ? catalog.length : limit + pageSize;
      update();
      grid.children[previous]?.querySelector('a').focus({preventScroll:true});
    };
    $('#clearResume').onclick = () => { save(key('last'),''); resume(); };
    $('#cardView').onclick = () => view(false);
    $('#compactView').onclick = () => view(true);
    view(read('forge-catalog-view') === 'list');
    const more = $('#navMore');
    document.addEventListener('click',e => { if (!more.contains(e.target)) more.open = false; });
    document.addEventListener('keydown',e => {
      if (e.key === 'Escape' && more.open) { more.open = false; more.querySelector('summary').focus(); }
      if (e.key !== '/' || e.ctrlKey || e.altKey || e.metaKey || e.target.closest('input,select,textarea,[contenteditable]')) return;
      e.preventDefault();
      $('#problemGrid').scrollIntoView();
      filters.q.focus({preventScroll:true});
    });
    const anchors = all('.study-nav a[href^="#"]');
    function section() {
      const visible = anchors.filter(a => a.getClientRects().length);
      const current = visible.filter(a => $(a.hash).getBoundingClientRect().top <= 100)
        .sort((a,b) => $(b.hash).getBoundingClientRect().top - $(a.hash).getBoundingClientRect().top)[0];
      const last = visible.find(a => a.hash === '#weakness' && $(a.hash).getBoundingClientRect().bottom <= innerHeight + 2);
      anchors.forEach(a => a.removeAttribute('aria-current'));
      (last || current || visible[0])?.setAttribute('aria-current','location');
    }
    window.addEventListener('scroll',section,{passive:true});
    window.addEventListener('storage',async e => {
      if (e.key === 'forge-ai-handwriting-progress-updated:' + owner && owner !== 'guest') await syncProgress();
      else if (!e.key?.startsWith('if-hand:v1:' + owner + ':')) return;
      else if (e.key === key('last')) return resume();
      else if (!/:(rounds|star|mark):\d+$/.test(e.key)) return;
      render();
    });
    update();
    section();
  }
  window.handwritingReady.then(() => {
    document.body.classList.remove('auth-checking');
    document.body.classList.add(online ? 'is-authenticated' : owner === 'guest' ? 'is-guest' : 'auth-error');
    if (owner === 'guest' && location.protocol !== 'file:') {
      $('#guestMode').hidden = false;
      $('#guestLoginLink').href = auth.authHref('/pages/login.html');
      $('#guestRegisterLink').href = auth.authHref('/pages/register.html');
    }
    $('#connection').textContent = online ? '进度已与书架同步' : owner === 'guest' ? '游客进度保存在本机' : '书架暂时无法同步';
    setup();
  });
})();
