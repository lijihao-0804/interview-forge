<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>Hot 100 算法题库 · Interview Forge</title>
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="#5654d4">
<script src="assets/time-utils.js?v=2"></script>
<script src="assets/navigation-policy.js?v=2" defer></script>
<link rel="stylesheet" href="assets/guide/tour.css?v=1">
<script src="assets/guide/tour.js?v=1" defer></script>
<script src="assets/theme-toggle.js?v=4" defer></script>
<script src="assets/guest-auth.js?v=3"></script>
<link rel="stylesheet" href="assets/uplot.min.css?v=__ASSET_VERSION__">
<style>
@font-face{font-family:"Inter";src:url("assets/fonts/Inter-Variable.woff2") format("woff2");font-weight:100 900;font-style:normal;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:"JetBrains Mono";src:url("assets/fonts/JetBrainsMono-Variable.woff2") format("woff2");font-weight:100 800;font-style:normal;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}

:root{
  color-scheme:light dark;
  --font-sans:"Inter","PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,-apple-system,"Segoe UI",sans-serif;
  --font-mono:"JetBrains Mono","Cascadia Code",Consolas,"Microsoft YaHei",monospace;
  --bg:#f5f6fb;--panel:#fff;--panel-soft:#f2f4fb;--text:#172033;--muted:#58667d;
  --line:#d6dded;--brand:#5654d4;--brand-strong:#4543bd;--brand-soft:#eeedff;
  --success:#13764b;--success-soft:#e7f6ee;--warning:#a45a00;--danger:#c1363e;
  --hot-hm-1:#9be9a8;--hot-hm-2:#40c463;--hot-hm-3:#30a14e;--hot-hm-4:#216e39;
  --shadow:0 14px 38px rgba(31,42,68,.075)
}
@media(prefers-color-scheme:dark){:root{
  --bg:#0f131b;--panel:#181e29;--panel-soft:#141a24;--text:#edf2fb;--muted:#a7b2c4;
  --line:#313b4c;--brand:#b2b0ff;--brand-strong:#cbc9ff;--brand-soft:#292955;
  --success:#79d8a8;--success-soft:#17382b;--warning:#ffc474;--danger:#ff969d;
  --hot-hm-1:#6fc98c;--hot-hm-2:#3db863;--hot-hm-3:#23944b;--hot-hm-4:#136b33;
  --shadow:0 18px 46px rgba(0,0,0,.22)
}}
*{box-sizing:border-box}
*{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,var(--muted) 45%,transparent) transparent}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--muted) 45%,transparent);border-radius:8px;border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:color-mix(in srgb,var(--muted) 72%,transparent);border:2px solid transparent;background-clip:padding-box}
html{background:var(--bg);scroll-behavior:smooth}
body{margin:0;min-width:0;color:var(--text);background:var(--bg);font:15px/1.65 var(--font-sans)}
a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
button,input,select{font:inherit}button{color:inherit}
:focus-visible{outline:3px solid color-mix(in srgb,var(--brand) 48%,transparent);outline-offset:3px}
.skip-link{position:absolute;left:12px;top:-60px;z-index:10;padding:8px 12px;border:1px solid var(--line);border-radius:8px;color:var(--text);background:var(--panel)}
.skip-link:focus{top:12px}
.shell{width:min(calc(100% - 64px),max(1240px,92%),2400px);margin:auto;padding:0 0 92px}
.masthead{display:flex;align-items:center;justify-content:space-between;gap:20px;min-height:76px}
.brand{display:inline-flex;align-items:center;gap:10px;color:var(--text);font-size:22px;font-weight:740;letter-spacing:-.055em;white-space:nowrap}
.brand:hover{text-decoration:none}.brand img{width:34px;height:34px;border-radius:9px}
.hero{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(245px,.75fr);align-items:center;gap:clamp(24px,5vw,64px);padding:clamp(24px,3vw,36px);border:1px solid var(--line);border-radius:16px;color:var(--text);background:var(--panel)}
.hero-copy,.example{min-width:0}
h1{margin:0;font-size:clamp(30px,3.3vw,48px);line-height:1.16;letter-spacing:-.045em}
.sub{max-width:32em;margin:12px 0 0;color:var(--muted);font-size:16px}
.hero-actions{display:flex;align-items:center;flex-wrap:wrap;gap:8px 18px;margin-top:23px}
.hero-actions :is(a,button){display:inline-flex;align-items:center;justify-content:center;min-height:44px;font-size:14px;font-weight:670}
.hero-cta{padding:8px 17px;border-radius:8px;color:var(--panel);background:var(--brand)}
.hero-cta:hover{background:var(--brand-strong);text-decoration:none}
.hero-route{color:var(--brand-strong);text-decoration:underline;text-underline-offset:4px}
.hero :focus-visible{outline:2px solid var(--brand);outline-offset:3px}
.example{display:block;padding:16px 18px;border:1px solid var(--line);border-radius:10px;color:var(--text);background:var(--panel-soft)}
.example:hover{border-color:var(--brand);text-decoration:none}
.example-title{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:15px;font-weight:650}
.example-title::after,.entry-jump::after{content:"";flex:none;width:7px;height:7px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(-45deg)}
.example-title::after{color:var(--muted)}
.example-values{display:flex;gap:6px;margin:15px 0 9px}
.example-cell{display:grid;flex:1;place-items:center;min-width:0;height:44px;border:1px solid var(--line);border-radius:5px;color:var(--muted);background:var(--panel);font:600 20px var(--font-mono)}
.example-cell.is-sum{border-color:color-mix(in srgb,var(--brand) 40%,var(--line));color:var(--brand-strong);background:var(--brand-soft);font-weight:750}
.example-result{color:var(--muted);font-size:13px}.example-result b{margin-left:8px;color:var(--brand-strong);font:600 13px var(--font-mono)}
.connection{display:inline-flex;align-items:center;gap:7px;color:var(--muted);font-size:13px}
.connection::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--warning)}
.connection.online::before{background:var(--success)}
.stats{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:9px;margin:16px 0}
.stat{min-width:0;padding:10px 13px;border:1px solid var(--line);border-radius:13px;background:var(--panel);box-shadow:0 5px 18px rgba(31,42,68,.035)}
.stat>span{color:var(--muted);font-size:12px}.stat>strong{display:block;margin-top:1px;font-size:23px;line-height:1.25;font-variant-numeric:tabular-nums}
.stat .goal-line{display:flex;align-items:center;gap:6px;margin-top:2px}
.stat .goal-line input{width:52px;padding:2px 5px;border:1px solid var(--line);border-radius:6px;color:var(--text);background:var(--panel-soft);font-size:12px}
.stat .goal-hint{font-size:11px;color:var(--muted)}
.metric-note{display:block;margin-top:5px;color:var(--muted);font-size:12px;line-height:1.45}
.metric-note b{color:var(--text);font-weight:650}
.metric-note.positive{color:var(--success)}.metric-note.negative{color:var(--warning)}
.ui-error{display:flex;align-items:center;justify-content:center;gap:9px;flex-wrap:wrap;min-height:100%;padding:12px;color:var(--muted);text-align:center}
.metric-progress{margin:8px 0 0}.metric-progress .progress-head{margin-bottom:5px;font-size:11px}.metric-progress .bar{height:6px}
.dashboard-nav,.nav-primary{display:flex;align-items:center;gap:4px}
.dashboard-nav a,.dashboard-nav summary,.dashboard-nav button{display:flex;align-items:center;min-height:42px;padding:6px 12px;border:0;border-radius:7px;color:var(--text);background:transparent;font:inherit;font-size:14px;font-weight:580;cursor:pointer}
.dashboard-nav a:hover,.dashboard-nav summary:hover,.dashboard-nav button:hover:enabled{color:var(--brand-strong);background:var(--brand-soft);text-decoration:none}
.nav-more{position:relative}
.nav-more summary{gap:9px;list-style:none}
.nav-more summary::-webkit-details-marker{display:none}
.nav-more summary::after{content:"";width:6px;height:6px;margin-top:-4px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}
.nav-more[open] summary::after{margin-top:3px;transform:rotate(225deg)}
.nav-menu{position:absolute;z-index:5;top:calc(100% + 5px);right:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px;min-width:232px;max-width:calc(100vw - 32px);padding:8px;border:1px solid var(--line);border-radius:12px;background:var(--panel);box-shadow:0 8px 28px rgba(20,28,55,.15)}
.nav-menu a,.nav-menu button{min-height:42px;padding:6px 10px;justify-content:flex-start;white-space:nowrap}
.hero-actions .lc-button{padding:10px 18px;border:1px solid var(--line);border-radius:10px;cursor:pointer;color:var(--brand-strong);background:var(--brand-soft)}
.hero-actions .lc-button:disabled{color:var(--muted);background:var(--panel-soft);cursor:default}
.lc-sync-mask{position:fixed;inset:0;z-index:10000;display:flex;align-items:center;justify-content:center;padding:18px;background:rgba(10,14,22,.55);backdrop-filter:blur(3px)}
.lc-sync-mask[hidden]{display:none}
.lc-sync-dialog{width:min(100%,470px);padding:21px;border:1px solid var(--line);border-radius:16px;color:var(--text);background:var(--panel);box-shadow:0 24px 70px rgba(10,14,22,.28)}
.lc-sync-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px}
.lc-sync-head h2{margin:0;font-size:20px}.lc-sync-close{width:34px;height:34px;padding:0;border:1px solid var(--line);border-radius:9px;color:var(--muted);background:var(--panel-soft);cursor:pointer;font-size:20px;line-height:1}
.lc-sync-dialog.is-success{border-color:color-mix(in srgb,var(--success) 38%,var(--line))}.lc-sync-dialog.is-error{border-color:color-mix(in srgb,var(--danger) 38%,var(--line))}
.lc-sync-dialog.is-success .lc-sync-title{color:var(--success)}.lc-sync-dialog.is-error .lc-sync-title{color:var(--danger)}
.lc-sync-message{margin:13px 0 0;color:var(--muted);white-space:pre-line}.lc-sync-actions{display:flex;justify-content:flex-end;gap:9px;flex-wrap:wrap;margin-top:20px}
.lc-sync-actions a,.lc-sync-actions button{padding:7px 12px;border:1px solid var(--line);border-radius:9px;color:var(--text);background:var(--panel-soft);cursor:pointer}.lc-sync-actions a:hover{color:var(--brand);text-decoration:none}.lc-sync-actions .primary{border-color:var(--brand);color:#fff;background:var(--brand)}
.notice{margin:0 0 18px;padding:12px 14px;border:1px solid color-mix(in srgb,var(--warning) 35%,var(--line));border-radius:12px;background:color-mix(in srgb,var(--warning) 7%,var(--panel));color:var(--text)}
.notice code{padding:.12em .34em;border-radius:4px;background:var(--panel-soft);color:var(--brand)}
.guest-mode{display:flex;align-items:center;justify-content:space-between;gap:10px 20px;margin:0;padding:12px 2px;border-bottom:1px solid var(--line)}
.guest-mode[hidden]{display:none}.guest-copy{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 12px;min-width:0}.guest-copy strong{font-size:14px}.guest-copy p{margin:0;color:var(--muted);font-size:13px}
.guest-mode-actions{display:flex;align-items:center;gap:4px;flex:none}.guest-mode-actions a{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:4px 10px;border-radius:6px;color:var(--brand-strong);font-size:13px;font-weight:650}.guest-mode-actions .primary{background:var(--brand-soft)}
body.auth-checking .auth-private,body.is-guest .auth-private,body.auth-error .auth-private{display:none!important}
.progress-section{margin:0 0 22px}
.progress-head{display:flex;justify-content:space-between;gap:12px;margin-bottom:7px;color:var(--muted);font-size:13px}.progress-head strong{color:var(--text)}
.bar{height:9px;overflow:hidden;border-radius:999px;background:var(--line)}.bar>div{width:0;height:100%;background:linear-gradient(90deg,var(--brand),var(--success));transition:width .22s ease}
.workspace{margin-top:26px;scroll-margin-top:18px}
.catalog-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:0 0 12px}
.catalog-head h2{margin:0;font-size:clamp(22px,2vw,28px);line-height:1.3;letter-spacing:-.03em}
.result-count{color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.controls{display:flex;gap:12px;margin:0 0 16px}
.controls .field{flex:1}.controls .field:first-child{flex:2}
.catalog-progress{margin:-4px 0 16px;color:var(--muted);font-size:13px}
.catalog-progress summary{width:fit-content;max-width:100%;cursor:pointer}
.catalog-progress p{margin:6px 0 0}
.field{display:grid;gap:6px;min-width:0}.field label{color:var(--muted);font-size:13px;font-weight:650}
.field input,.field select{width:100%;min-width:0;padding:9px 10px;border:1px solid var(--line);border-radius:9px;color:var(--text);background:var(--panel-soft)}
.controls input,.controls select{min-height:44px;background:var(--panel)}
.field input::placeholder{color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(285px,100%),1fr));gap:10px}
.card{position:relative;min-width:0;padding:16px 18px;border:1px solid var(--line);border-radius:11px;background:var(--panel)}
.card:focus-within,.card:hover{border-color:color-mix(in srgb,var(--brand) 58%,var(--line))}
.card.studied{box-shadow:inset 3px 0 var(--success)}
.card-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;flex-wrap:wrap}
.card h3{min-width:0;margin:0;font-size:17px;line-height:1.45}
.card h3 a{color:var(--text);overflow-wrap:anywhere}.card h3 a:hover{color:var(--brand)}
.problem-number{margin-right:7px;color:var(--muted);font:500 13px var(--font-mono)}
.practice-links{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;margin-top:10px;font-size:13px}
.practice-links a{display:inline-flex;align-items:center;min-height:32px;font-weight:650}
.practice-links .native-status{color:var(--muted)}
.practice-links .native-status[data-state="accepted"]{color:var(--success)}
.grid.is-compact .practice-links{grid-column:1/-1;margin:0}
.card.public .card-head{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start}
.card.public .entry-jump{display:flex;align-items:center;align-self:center;margin-left:auto;color:var(--muted)}
.card.public:hover .entry-jump{color:var(--brand)}
.round-count{flex:0 0 auto;padding:2px 7px;border-radius:999px;color:var(--success);background:var(--success-soft);font-size:12px;font-variant-numeric:tabular-nums}
.meta{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin:9px 0 5px;color:var(--muted);font-size:12px}.pill{padding:2px 8px;border-radius:6px;color:var(--brand);background:var(--brand-soft)}
.difficulty-简单{color:var(--success)}.difficulty-中等{color:var(--warning)}.difficulty-困难{color:var(--danger)}
.method{color:var(--muted);font-size:14px;overflow-wrap:anywhere}
.card-actions{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:12px;padding-top:11px;border-top:1px solid var(--line);flex-wrap:wrap}
.last-study{min-width:0;width:100%;color:var(--muted);font-size:12px;line-height:1.5;white-space:normal;overflow-wrap:anywhere}
.card-buttons{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-left:auto}
.round-button{flex:0 0 auto;padding:6px 9px;border:1px solid color-mix(in srgb,var(--brand) 34%,var(--line));border-radius:8px;color:var(--brand);background:var(--brand-soft);cursor:pointer}
.round-button:hover:not(:disabled){border-color:var(--brand);color:var(--brand-strong)}.round-button:disabled{cursor:not-allowed;opacity:.52}
.muted{color:var(--muted)}
.history-empty{padding:12px 0;color:var(--muted)}
.empty{padding:42px 18px;border:1px dashed var(--line);border-radius:14px;color:var(--muted);text-align:center}
.toast{min-height:24px;margin:14px 0 0;color:var(--muted);text-align:center}
.toast.success{color:var(--success)}
.toast.error{color:var(--danger);font-weight:650}
.review-section{margin:0 0 22px;padding:16px;border:1px solid var(--line);border-radius:15px;background:var(--panel);box-shadow:var(--shadow)}
.review-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:10px}
.review-head h2{margin:0;font-size:18px}
.review-summary{color:var(--muted);font-size:13px}
.review-summary strong{color:var(--warning)}
.review-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:9px}
.review-forecast{display:flex;align-items:flex-end;gap:8px;min-height:54px;margin:0 0 12px;padding:8px 11px;border:1px solid var(--line);border-radius:10px;background:var(--panel-soft)}
.review-forecast-title{align-self:center;flex:none;color:var(--muted);font-size:12px}.review-forecast-days{display:flex;align-items:flex-end;justify-content:space-around;gap:7px;min-width:0;flex:1}
.review-forecast-day{display:grid;justify-items:center;gap:3px;min-width:24px;color:var(--muted);font-size:10px;line-height:1.2}.review-forecast-bar{width:12px;height:var(--bar-height,4px);min-height:4px;border-radius:4px 4px 2px 2px;background:var(--brand);opacity:.78}.review-forecast-day strong{color:var(--text);font-size:10px;font-weight:600}
.review-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 11px;border:1px solid var(--line);border-radius:10px;background:var(--panel-soft)}
.review-item a{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}
.review-item a:hover{color:var(--brand);text-decoration:underline}
.review-item .due-badge{flex:0 0 auto;padding:2px 8px;border-radius:999px;font-size:12px;color:var(--success);background:var(--success-soft)}
/* 移动端防溢出：网格/弹性子项允许收缩，长标题不再撑宽 1fr 轨道把整页顶破 */
.quick-cards>*,.review-list>*,.shelf-due-list>*,.review-item,.plan-item,.mock-item,.weak-list li{min-width:0;max-width:100%}
.review-item.due-overdue .due-badge{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.review-empty{padding:14px 4px;color:var(--muted);font-size:13px}
.due-pill{flex:0 0 auto;padding:2px 7px;border-radius:999px;font-size:12px;color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,var(--panel))}
.due-pill.overdue{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.ac-pill{flex:0 0 auto;padding:2px 7px;border-radius:999px;font-size:12px;color:var(--success);background:var(--success-soft)}
.mark-pill{flex:0 0 auto;padding:2px 7px;border-radius:999px;font-size:12px}
.mark-pill.weak{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.mark-pill.reviewing{color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,var(--panel))}
.mark-pill.mastered{color:var(--success);background:var(--success-soft)}
.card.due{box-shadow:inset 3px 0 var(--warning)}
.card.due.overdue{box-shadow:inset 3px 0 var(--danger)}
.pick-card{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:11px 13px;border:1px solid var(--line);border-radius:11px;background:var(--panel-soft)}
.pick-card a{font-weight:650;color:var(--text)}
.pick-card a:hover{color:var(--brand)}
.pick-meta{display:flex;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:13px}
.export-buttons{display:flex;gap:7px;flex-wrap:wrap}
.weak-list{list-style:none;margin:0;padding:0}
.weak-list li{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 0;border-bottom:1px solid var(--line)}
.weak-list li:last-child{border-bottom:0}
.weak-list a{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}
.weak-list a:hover{color:var(--brand)}
.weak-clear{border:1px solid var(--line);border-radius:7px;padding:3px 8px;color:var(--muted);background:transparent;cursor:pointer;font-size:12px}
.mark-select{border:1px solid var(--line);border-radius:7px;padding:3px 6px;color:var(--muted);background:var(--panel-soft);font-size:12px}
.mark-action{min-height:38px;padding:6px 9px;border:1px solid var(--line);border-radius:8px;color:var(--muted);background:var(--panel);cursor:pointer;font-size:12px}
.plan-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 11px;border:1px solid var(--line);border-radius:10px;background:var(--panel-soft)}
.plan-item a{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text);font-weight:650}
.plan-item .pick-meta{flex:0 0 150px;align-items:center;justify-content:flex-start}
.plan-item a:hover{color:var(--brand)}
.plan-reason{flex:0 0 auto;padding:2px 8px;border-radius:999px;font-size:12px}
.plan-reason.due{color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,var(--panel))}
.plan-reason.weak{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.plan-reason.new{color:var(--brand);background:var(--brand-soft)}
.mock-setup{display:grid;grid-template-columns:repeat(6,minmax(100px,1fr));gap:12px}
.mock-settings{margin-top:8px;border:1px solid var(--line);border-radius:10px;background:var(--panel-soft)}
.mock-settings summary{padding:8px 12px;color:var(--brand);font-weight:650;cursor:pointer}
.mock-settings[open] .mock-setup{padding:4px 12px 12px}
.mock-timer{font-variant-numeric:tabular-nums;font-weight:750;color:var(--brand);font-size:18px}
.mock-timer.urgent{color:var(--danger)}
.mock-list{display:grid;gap:9px;margin-top:14px}
.mock-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--panel-soft)}
.mock-item a{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text);font-weight:650}
.mock-item a:hover{color:var(--brand)}
.mock-actions{display:flex;gap:7px;flex:0 0 auto}
.mock-btn{border:1px solid var(--line);border-radius:8px;padding:4px 9px;color:var(--brand);background:var(--brand-soft);cursor:pointer;font-size:12px}
.mock-btn.skip{color:var(--muted);background:transparent}
.mock-report{line-height:1.9;margin-top:12px;padding:12px 14px;border:1px solid var(--line);border-radius:11px;background:var(--panel-soft)}
@media(min-width:761px) and (max-width:1100px){.mock-setup{grid-template-columns:repeat(3,1fr)}}
@media(max-width:760px){.mock-setup{grid-template-columns:repeat(2,1fr)}}
@media(max-width:520px){.mock-setup{grid-template-columns:1fr}}
.track-section{margin:22px 0 0;padding:16px;border:1px solid var(--line);border-radius:15px;background:var(--panel);box-shadow:var(--shadow)}
.track-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.track-head h2{margin:0;font-size:18px}
.track-sub{color:var(--muted);font-size:13px}
.heatmap{display:grid;gap:3px;overflow-x:auto;padding-bottom:4px}
.heatmap:empty{display:none}
.hm-cell{border-radius:2px;background:var(--panel-soft);border:1px solid var(--line)}
.heatmap>.hm-cell{height:clamp(14px,1.3vw,24px)}
.hm-label{display:flex;align-items:center;justify-content:center;min-width:14px;font-size:10px;color:var(--muted);white-space:nowrap}
.hm-month{justify-content:flex-start}
.hm-cell.level-0{background:var(--panel-soft);border-color:var(--line)}
.hm-cell.level-1{background:var(--hot-hm-1);border-color:transparent}
.hm-cell.level-2{background:var(--hot-hm-2);border-color:transparent}
.hm-cell.level-3{background:var(--hot-hm-3);border-color:transparent}
.hm-cell.level-4{background:var(--hot-hm-4);border-color:transparent}
.hm-legend{display:flex;align-items:center;gap:6px;margin-top:8px;font-size:11px;color:var(--muted)}
.hm-legend i{width:11px;height:11px;border-radius:2px;display:inline-block}
.hm-legend{display:flex;align-items:center;gap:5px;margin-top:10px;color:var(--muted);font-size:12px;flex-wrap:wrap}
#heatmapDetail{min-height:20px;margin-top:8px;color:var(--muted);font-size:13px}
.trend-chart{margin-top:18px;max-width:100%}
.trend-chart .u-title{font-size:14px;color:var(--muted)}
#trend,#trend .uplot,#trend .u-wrap{min-width:0}
#trend .uplot,#trend .u-wrap{width:100%;max-width:100%}
.quick-cards{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:start;margin:0 0 22px}
.quick-cards .review-section{margin:0}
.quick-cards .review-list{display:grid;grid-template-columns:1fr;align-content:start;gap:8px;max-height:156px;overflow-y:auto;overscroll-behavior:contain;padding-right:4px}
#reviewList,#pickCard{scrollbar-width:thin}
#reviewList::-webkit-scrollbar,#pickCard::-webkit-scrollbar{width:6px}
.more-section{margin:22px 0 0;display:grid;grid-template-columns:minmax(0,1fr);gap:18px}
.more-section>section{margin:0}
.mock-check{display:flex;gap:6px;align-items:center;font-size:13px;color:var(--muted);margin-top:10px}
.shelf-due-fold{margin-top:12px;border:1px solid var(--line);border-radius:11px;background:var(--panel-soft)}
.shelf-due-fold summary{cursor:pointer;padding:9px 12px;font-weight:650;color:var(--text);list-style:none}
.shelf-due-fold summary::-webkit-details-marker{display:none}
.shelf-due-fold summary::before{content:"▸ ";color:var(--brand)}
.shelf-due-fold[open] summary::before{content:"▾ "}
.shelf-due-list{display:grid;gap:7px;padding:0 12px 12px}
.shelf-due-list{max-height:220px;overflow-y:auto;overscroll-behavior:contain}
.shelf-due-link{flex:0 0 auto;color:var(--brand);font-size:13px;text-decoration:none;white-space:nowrap}
.shelf-due-link:hover{text-decoration:underline}
@media(max-width:980px){.quick-cards{grid-template-columns:minmax(0,1fr)}}
@media(min-width:1440px){
  .hero{grid-template-columns:minmax(0,1fr) minmax(245px,440px)}
  .controls{max-width:1240px}
  .grid{grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px}
}
footer{margin-top:25px;color:var(--muted);text-align:center;font-size:13px}
@media(max-width:1050px){.stats{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:840px){
  .shell{width:calc(100% - 32px)}
  .masthead{min-height:66px;gap:10px}
  .hero{gap:22px;padding:28px}
  .dashboard-nav a,.dashboard-nav summary{padding-inline:9px}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:420px){
  .review-forecast{display:grid;grid-template-columns:minmax(0,1fr)}
  .review-forecast-days{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px}
  .review-forecast-day{min-width:0}
}
@media(max-width:660px){
  .masthead{flex-wrap:wrap;gap:0;padding:13px 0 7px}
  .brand{font-size:20px}.brand img{width:30px;height:30px}
  .dashboard-nav{width:100%;justify-content:space-between}
  .nav-primary{gap:1px}.nav-primary a:first-child{padding-left:0}
  .hero{grid-template-columns:1fr;gap:14px;padding:20px;border-radius:16px}
  .hero-actions{margin-top:11px}.sub{margin-top:7px;font-size:14px}
  .example{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-areas:"title result" "values values";gap:8px 12px;align-items:center;padding:12px 14px}
  .example-title{grid-area:title}.example-title::after{display:none}
  .example-result{grid-area:result;justify-self:end}
  .example-values{grid-area:values;margin:0}.example-cell{height:33px;font-size:17px}
  .guest-mode{align-items:flex-start;gap:6px;padding:12px 0}
  .guest-copy{display:block}.guest-copy p{margin-top:2px;line-height:1.5}
  .guest-mode-actions{gap:0}.guest-mode-actions a{padding-inline:7px}
  .controls{flex-wrap:wrap;gap:8px}.controls .field{min-width:110px}.controls .field:first-child{min-width:min(210px,100%)}
  .card{padding:14px 16px}.workspace{margin-top:20px}
}
@media(max-width:520px){
  .dashboard-nav a,.dashboard-nav summary{padding-inline:8px}
  .shell{width:calc(100% - 24px)}
  .card-actions{align-items:flex-end}.last-study{white-space:normal}
  .mark-select,.weak-clear,.mock-btn{min-height:38px}.plan-item .pick-meta{flex-basis:auto}
}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
/* 手动主题切换（theme-toggle.js 写入 data-theme） */
html[data-theme="dark"]{color-scheme:dark;
  --bg:#0f131b;--panel:#181e29;--panel-soft:#141a24;--text:#edf2fb;--muted:#a7b2c4;
  --line:#313b4c;--brand:#b2b0ff;--brand-strong:#cbc9ff;--brand-soft:#292955;
  --success:#79d8a8;--success-soft:#17382b;--warning:#ffc474;--danger:#ff969d;
  --hot-hm-1:#6fc98c;--hot-hm-2:#3db863;--hot-hm-3:#23944b;--hot-hm-4:#136b33;
  --shadow:0 18px 46px rgba(0,0,0,.22)
}
html[data-theme="light"]{color-scheme:light;--bg:#f3f5fa;--panel:#fff;--panel-soft:#f7f8fc;--text:#172033;--muted:#647188;--line:#dce2ec;--brand:#5654d4;--brand-strong:#4543bd;--brand-soft:#eeedff;--success:#13764b;--success-soft:#e7f6ee;--warning:#a45a00;--danger:#c1363e;--hot-hm-1:#9be9a8;--hot-hm-2:#40c463;--hot-hm-3:#30a14e;--hot-hm-4:#216e39;--shadow:0 14px 38px rgba(31,42,68,.075)}
  /* P2-2 骨架屏 */
  .skeleton{position:relative;overflow:hidden;background:var(--panel-soft);border-radius:9px;min-height:42px}
  .skeleton::after{content:"";position:absolute;inset:0;transform:translateX(-100%);
  background:linear-gradient(90deg,transparent,color-mix(in srgb,var(--muted) 14%,transparent),transparent);
  animation:skel 1.4s infinite}
  @keyframes skel{100%{transform:translateX(100%)}}
  @media(prefers-reduced-motion:reduce){.skeleton::after{animation:none}}

.is-guest #forge-auth-pill{display:none!important}
/* Study workspace: keep the existing palette, give actions and content distinct levels. */
.shell{max-width:1600px}
.hero{background:linear-gradient(115deg,var(--panel),var(--brand-soft));border-color:color-mix(in srgb,var(--brand) 22%,var(--line))}
.hero-eyebrow{margin:0 0 10px;color:var(--brand-strong);font-size:12px;font-weight:750;letter-spacing:.13em}
.study-nav{position:sticky;top:0;z-index:4;display:flex;gap:6px;align-items:center;overflow-x:auto;margin:20px 0 16px;padding:9px;border:1px solid var(--line);border-radius:12px;background:var(--panel);box-shadow:0 5px 18px rgba(31,42,68,.06)}
.study-nav a{flex:none;display:inline-flex;align-items:center;min-height:40px;padding:7px 14px;border-radius:8px;color:var(--muted);font-weight:650;font-size:13px}
.study-nav a:hover,.study-nav a[aria-current="location"]{color:var(--brand-strong);background:var(--brand-soft);text-decoration:none}
#problemGrid,#review,#practice,#weakness,#activity{scroll-margin-top:86px}
.resume-strip{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:14px;padding:12px 16px;border:1px solid var(--line);border-radius:11px;background:var(--panel)}
.resume-strip[hidden]{display:none}.resume-strip span{color:var(--muted);font-size:12px}.resume-strip a{flex:1;font-weight:650}.resume-strip button{border:0;background:none;color:var(--muted);cursor:pointer;min-height:36px}
.workspace{padding:24px;border:1px solid var(--line);border-radius:16px;background:var(--panel-soft)}
.catalog-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.catalog-tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.catalog-sort{display:contents}
.catalog-tools label{font-size:12px;color:var(--muted)}
.catalog-tools select,.catalog-tools button,.filter-reset{min-height:40px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;color:var(--text);background:var(--panel);cursor:pointer}
.catalog-tools button[aria-pressed="true"]{color:var(--brand-strong);border-color:var(--brand);background:var(--brand-soft)}
.filter-summary{margin:0;color:var(--muted);font-size:13px}.filter-reset{color:var(--brand);font-size:13px}
.controls{flex-wrap:wrap}.controls .field{min-width:130px}.controls .field:first-child{flex:2;min-width:min(250px,100%)}
.grid.is-compact{grid-template-columns:1fr;gap:6px}
.grid.is-compact .card{display:grid;grid-template-columns:minmax(180px,1.4fr) minmax(140px,.8fr) minmax(160px,1fr);align-items:center;gap:8px 16px;padding:12px 16px}
.grid.is-compact .card h3{font-size:15px}.grid.is-compact .meta{margin:0}.grid.is-compact .method{font-size:13px}.grid.is-compact .card-actions{grid-column:1/-1;margin-top:0;padding-top:8px}
.catalog-pagination{display:flex;align-items:center;justify-content:center;gap:14px;flex-wrap:wrap;padding:22px 0 0;color:var(--muted);font-size:13px}
.catalog-pagination[hidden]{display:none}.catalog-pagination button{min-height:44px;padding:8px 20px;border:1px solid var(--line);border-radius:9px;background:var(--panel);color:var(--brand-strong);font-weight:650;cursor:pointer}
.empty strong{display:block;color:var(--text);font-size:18px}.empty p{margin:8px 0 18px}
.more-section{margin-top:24px}.stats[aria-busy="true"]{opacity:.65}
@media(max-width:760px){.workspace{padding:16px 12px}.study-nav{margin-top:14px;padding:5px;border-radius:10px}.study-nav a{padding-inline:12px}.grid.is-compact .card{grid-template-columns:minmax(0,1fr);gap:5px}.grid.is-compact .card-actions{grid-column:auto}.catalog-toolbar{align-items:flex-start}.catalog-tools{gap:6px}.controls .field:first-child{flex-basis:100%}.hero-eyebrow{font-size:11px}.resume-strip a{flex-basis:60%}}
@media screen and (max-width:760px){
  .controls{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr)}
  .controls .field:first-child{grid-column:1/-1;min-width:0}
}
@media screen and (max-width:359px){
  .controls .auth-private{grid-column:1/-1;grid-template-columns:5em minmax(0,1fr);align-items:center}
}
@media print{.study-nav,.catalog-toolbar,.controls,.catalog-pagination{display:none}}
</style>
<link rel="stylesheet" href="assets/workspace-layout.css?v=20261212-mobile-layout">
</head>
<body data-forge-page="catalog" class="auth-checking">
<a class="skip-link" href="#problemGrid">跳到题目列表</a>
<main class="shell">
  <header class="masthead">
    <a class="brand" href="index.html" data-navigation-policy="same-tab" aria-label="Interview Forge 首页"><img src="assets/icons/icon-192.png" width="34" height="34" alt="">Interview Forge</a>
    <nav class="dashboard-nav" aria-label="学习入口">
      <div class="nav-primary">
        <a href="cockpit.html">中控台</a>
        <a href="library/index.html">学习书架</a>
        <a href="library/ai-handwriting/index.html" data-navigation-policy="same-tab">AI 与工程手写题</a>
        <a href="library/search.html">全文搜索</a>
      </div>
      <details class="nav-more" id="navMore">
        <summary>更多</summary>
        <div class="nav-menu">
          <a href="library/hot200-extra/index.html" data-navigation-policy="same-tab">Hot 200 补充题</a>
          <a href="books/hot100/00-总览/01-学习路线.html">学习路线</a>
          <a href="books/hot100/00-总览/02-算法模式地图.html">模式地图</a>
          <a href="books/hot100/00-总览/03-复习清单.html">复习清单</a>
          <a href="books/hot100/04-模板/01-Hot100算法模板.html">算法模板</a>
          <a href="pages/history.html">学习记录</a>
          <a href="guide.html">使用指南</a>
          <a href="pages/leetcode-connect.html" target="_blank" rel="noopener noreferrer">力扣连接</a>
        </div>
      </details>
    </nav>
  </header>
  <div class="workspace-account" id="workspaceAccount" role="group" aria-label="账号与协作"></div>
  <section class="hero" aria-labelledby="dashboardTitle">
    <div class="hero-copy">
      <h1 id="dashboardTitle">Hot 100 算法题库</h1>
      <div class="hero-actions">
        <a class="hero-cta" href="#problemGrid">浏览题目</a>
        <button class="lc-button" id="leetcodeSyncBtn" data-online-action type="button" disabled>一键同步</button>
      </div>
    </div>
    <a class="example" href="books/hot100/03-题解/01-哈希表/0001-两数之和.html" data-navigation-policy="user-preference" aria-label="查看两数之和题解。数组 2、7、11、15 中，2 与 7 的和等于目标值 9。">
      <span class="example-title">两数之和</span>
      <span class="example-values" aria-hidden="true">
        <span class="example-cell is-sum">2</span><span class="example-cell is-sum">7</span>
        <span class="example-cell">11</span><span class="example-cell">15</span>
      </span>
      <span class="example-result">目标和 9 <b>2 + 7 = 9</b></span>
    </a>
  </section>
  <div class="resume-strip" id="resumeStrip" hidden><span>本机最近打开</span><a id="resumeProblem" data-navigation-policy="user-preference"></a><button id="clearResume" type="button" aria-label="清除本机最近打开记录">清除</button></div>
  <nav class="study-nav" aria-label="本页快速导航">
    <a href="#problemGrid" aria-current="location">题目目录</a>
    <a href="#review" class="auth-private">今日复习</a>
    <a href="#practice" class="auth-private">限时模拟</a>
    <a href="#weakness" class="auth-private">薄弱清单</a>
    <a href="#activity" class="auth-private">学习轨迹</a>
    <a href="library/index.html">学习书架</a>
  </nav>
  <div class="lc-sync-mask" id="leetcodeSyncModal" hidden>
    <section class="lc-sync-dialog" id="leetcodeSyncDialog" role="dialog" aria-modal="true" aria-labelledby="leetcodeSyncTitle" aria-describedby="leetcodeSyncMessage" tabindex="-1">
      <div class="lc-sync-head"><h2 class="lc-sync-title" id="leetcodeSyncTitle">力扣同步</h2><button class="lc-sync-close" id="leetcodeSyncClose" type="button" aria-label="关闭同步提示">×</button></div>
      <p class="lc-sync-message" id="leetcodeSyncMessage"></p>
      <div class="lc-sync-actions"><a id="leetcodeSyncConnect" href="pages/leetcode-connect.html" target="_blank" rel="noopener noreferrer" hidden>前往力扣连接</a><button class="primary" id="leetcodeSyncDone" type="button">知道了</button></div>
    </section>
  </div>
  <div id="serverNotice" class="notice" hidden>学习服务暂时不可用，请检查网络后重试；若持续失败请联系管理员。<button id="serverRetry" class="round-button" type="button">重试</button></div>
  <section class="guest-mode" id="guestMode" hidden aria-live="polite">
    <div class="guest-copy"><strong id="guestModeTitle">游客模式</strong><p id="guestModeCopy">可直接查看全部题解，登录后可保存学习进度。</p></div>
    <div class="guest-mode-actions"><a id="guestLoginLink" href="pages/login.html" data-navigation-policy="same-tab">登录</a><a class="primary" id="guestRegisterLink" href="pages/register.html" data-navigation-policy="same-tab">注册</a></div>
  </section>
  <section class="workspace" id="problemGrid" aria-labelledby="catalogTitle" tabindex="-1">
    <div class="catalog-head"><h2 id="catalogTitle">题目目录</h2><span class="result-count" id="resultCount" role="status" aria-atomic="true">共 __PROBLEM_COUNT__ 道题</span></div>
    <section class="controls" aria-label="筛选题目">
      <div class="field"><label for="search">搜索</label><input id="search" type="search" placeholder="题号、题名或方法" aria-keyshortcuts="/" autocomplete="off"></div>
      <div class="field"><label for="difficulty">难度</label><select id="difficulty"><option value="">全部难度</option><option>简单</option><option>中等</option><option>困难</option></select></div>
      <div class="field"><label for="category">专题</label><select id="category"><option value="">全部专题</option></select></div>
      <div class="field auth-private"><label for="progressLanguage">刷题语言</label><select id="progressLanguage" title="同题同语言按北京时间计轮，同一天多次通过算一轮" disabled><option value="">全部语言</option><option value="java">Java</option><option value="python">Python</option><option value="cpp">C++</option><option value="go">Go</option><option value="c">C</option></select></div>
      <div class="field auth-private" id="statusField"><label for="status">学习轮次</label><select id="status" disabled><option value="">全部轮次</option><option value="new">尚未完成（0 轮）</option><option value="once">完成 1 轮</option><option value="repeat">完成 2 轮及以上</option><option value="due">待复习（整题）</option><option value="weak">薄弱（整题）</option></select></div>
    </section>
    <div class="catalog-toolbar">
      <p class="filter-summary" id="filterSummary">专题顺序</p>
      <div class="catalog-tools">
        <button id="resetFilters" class="filter-reset" type="button" hidden>清除筛选</button>
        <div class="catalog-sort"><label for="sortOrder">排序</label><select id="sortOrder"><option value="topic">专题顺序</option><option value="number">题号升序</option><option value="difficulty">由易到难</option></select></div>
        <div role="group" aria-label="题目显示方式"><button type="button" id="cardView" aria-pressed="true">卡片</button> <button type="button" id="compactView" aria-pressed="false">列表</button></div>
      </div>
    </div>
    <details class="catalog-progress auth-private" id="catalogProgress" hidden><summary id="catalogProgressSummary"></summary><p>单题按北京时间的 AC 日期计轮，手动记录复习也计入。同日每种语言各计一轮，全语言按日期合并。整套首轮需完成 90 题，后续每轮需超过半数已完成题目达到该轮。</p></details>
    <div id="grid" class="grid"></div>
    <div id="empty" class="empty" hidden><strong>没有找到匹配的题目</strong><p>试试更短的关键词，或清除筛选查看全部题目。</p><button id="emptyReset" class="filter-reset" type="button">清除筛选，浏览全部题目</button></div>
    <div id="catalogPagination" class="catalog-pagination" hidden><span id="visibleCount"></span><button id="loadMore" type="button">再显示 24 道</button><button id="showAll" type="button">显示全部</button></div>
  </section>
  <div class="stats auth-private" aria-busy="true" data-phone-before="personalWorkspace">
    <h2 class="phone-progress-heading">学习进度</h2>
      <div class="stat"><span>今日学习</span><strong id="goalText">0 / 3</strong><span class="metric-note"><b id="todayRounds">0</b> 轮完成 · 看题 <b id="todayViewed">0</b> · AC/提交 <b id="acTodayText">0 / 0</b></span><div class="goal-line"><span class="goal-hint">每日目标</span><input id="goalInput" data-online-action type="number" min="1" max="50" value="3" aria-label="每日目标轮次"></div></div>
      <div class="stat" title="至少 AC 一次的 Hot 100 题目进度"><span>首轮完成</span><strong><span id="completedCount">0</span> 题</strong><section class="progress-section metric-progress" aria-labelledby="progressLabel"><div class="progress-head"><span id="progressLabel">Hot 100 首轮进度</span><strong id="progressText">0 / __PROBLEM_COUNT__</strong></div><div id="progressBar" class="bar" role="progressbar" aria-label="至少完成一轮的题目" aria-valuemin="0" aria-valuemax="__PROBLEM_COUNT__" aria-valuenow="0"><div id="progress"></div></div></section><span class="metric-note">累计 AC/已解决 <b id="acTotalText">0 / 0</b> · 完整轮次 <b id="totalRounds">0</b></span></div>
      <div class="stat"><span>连续学习</span><strong><span id="streakCount">0</span> 天</strong><span class="metric-note" id="streakMessage">今天完成一轮，继续保持</span></div>
      <div class="stat"><span>近 7 天首解</span><strong><span id="weekSolved">0</span> 题</strong><span class="metric-note" id="weekDelta">较前 7 天 —</span></div>
      <div class="stat"><span>预计完成</span><strong id="estimatedFinish">计算中</strong><span class="metric-note">按近 28 天首解速度估算</span></div>
  </div>
  <div class="quick-cards auth-private" data-phone-before="personalWorkspace">
  <section class="review-section" aria-labelledby="reviewTitle" id="review">
    <div class="review-head"><h2 id="reviewTitle">今日待复习</h2><span id="reviewSummary" class="review-summary">正在读取…</span><a id="shelfDueLink" class="shelf-due-link" href="library/index.html" data-navigation-policy="same-tab" title="去书架查看各模块待复习章节">书架待复习 0 项 →</a><button id="remindButton" class="round-button" type="button">开启复习提醒</button></div>
    <div id="reviewForecast" class="review-forecast" role="img" aria-label="未来七天复习负荷"></div>
    <div id="reviewList" class="review-list"><div class="skeleton" style="flex:1"></div><div class="skeleton" style="flex:1"></div></div>
  </section>
  <section class="review-section" aria-labelledby="pickTitle">
    <div class="review-head"><h2 id="pickTitle">今日计划</h2><button id="pickAgain" class="round-button" data-online-action type="button">换一组</button></div>
    <div id="pickCard" class="review-list">正在读取…</div>
  </section>
  </div>
  <div class="more-section auth-private" id="personalWorkspace">
  <section class="review-section" aria-labelledby="weakTitle" id="weakness" tabindex="-1">
    <div class="review-head"><h2 id="weakTitle">薄弱清单</h2><a class="review-summary" href="books/hot100/00-总览/05-错题本.html" target="_blank" rel="noopener noreferrer">错题本页 →</a>
      <div class="export-buttons">
        <button class="round-button" data-online-action type="button" data-export="weak">导出薄弱清单</button>
        <button class="round-button" data-online-action type="button" data-export="anki">导出 Anki CSV</button>
        <button class="round-button" data-online-action type="button" data-export="records">导出记录 JSON</button>
        <button class="round-button" data-online-action type="button" data-export="db">备份数据库</button>
        <button class="round-button" data-online-action type="button" data-export="weekly">导出周报</button>
      </div>
    </div>
    <ul id="weakList" class="weak-list"></ul>
  </section>
  <section class="review-section" aria-labelledby="mockTitle" id="practice" tabindex="-1">
    <div class="review-head"><h2 id="mockTitle">限时模拟</h2><span id="mockStatus" class="review-summary">随机组卷，模拟考试节奏</span></div>
    <details id="mockSettings" class="mock-settings"><summary>模拟设置</summary><div class="mock-setup">
      <div class="field"><label for="mockCount">题目数</label><select id="mockCount"><option value="3">3 题</option><option value="5" selected>5 题</option><option value="10">10 题</option></select></div>
      <div class="field"><label for="mockMinutes">时长（分钟）</label><select id="mockMinutes"><option value="30">30</option><option value="60" selected>60</option><option value="90">90</option></select></div>
      <div class="field"><label for="mockCategory">专题</label><select id="mockCategory"><option value="">全部专题</option></select></div>
      <div class="field"><label for="mockDifficulty">难度</label><select id="mockDifficulty"><option value="">全部难度</option><option value="简单">简单</option><option value="中等">中等</option><option value="困难">困难</option></select></div>
      <div class="field"><label for="mockScope">抽题范围</label><select id="mockScope">
        <option value="all" selected>全部题目</option>
        <option value="today">今天学过的</option>
        <option value="recent">近 3 天学过的</option>
        <option value="recent7">近 7 天学过的</option>
        <option value="stale">需要复习的（逾期）</option>
        <option value="unseen">从未做过的</option>
      </select></div>
      <div class="field"><label for="mockLanguage">练习语言</label><select id="mockLanguage" disabled aria-describedby="mockLanguageHint"><option value="">不限语言</option><option value="python">Python</option><option value="java">Java</option><option value="cpp">C++</option><option value="javascript">JavaScript</option><option value="typescript">TypeScript</option><option value="go">Go</option><option value="c#">C#</option></select></div>
    </div><p id="mockLanguageHint" class="review-summary">选择「从未做过的」可按语言筛选。不限语言保留原有浏览与完成记录范围。</p><p id="mockPool" class="review-summary" role="status" aria-live="polite"></p></details>
    <div style="margin-top:12px;display:flex;gap:12px;align-items:center;flex-wrap:wrap"><button id="mockStart" class="round-button" data-online-action type="button">开始模拟</button><button id="mockAbandon" class="round-button" type="button" hidden>放弃本次</button><span id="mockTimer" class="mock-timer" role="timer" aria-live="off"></span></div>
    <div id="mockList" class="mock-list"></div>
    <div id="mockReport"></div>
  </section>
  <section class="track-section" aria-labelledby="trackTitle" id="activity" tabindex="-1">
    <div class="track-head"><h2 id="trackTitle">学习轨迹</h2><span id="heatmapDetail" class="track-sub">从首次学习至今；选择格子查看当日摘要，方向键可移动</span></div>
    <div id="heatmap" class="heatmap" role="list" aria-label="从首次学习至今的学习活跃热力图"></div>
<div class="hm-legend" aria-hidden="true"><span>无</span><i class="hm-cell level-0"></i><span>低</span><i class="hm-cell level-1"></i><i class="hm-cell level-2"></i><i class="hm-cell level-3"></i><i class="hm-cell level-4"></i><span>高</span><span style="margin-left:8px">绿色深浅 = 当日提交次数</span></div>
    <div class="track-head" style="margin-top:20px"><h3 id="trendTitle">近 14 天趋势</h3><span class="track-sub">每日看题与完成轮次</span></div>
    <div id="trend" class="trend-chart"></div>
  </section>
  </div>
  <div id="toast" class="toast" aria-live="polite"></div>
<footer><a href="guide.html">完整使用指南</a> · <a href="pages/leetcode-connect.html">力扣连接</a> · <span id="lcStatus" class="muted">力扣：检测中…</span> · <span id="connection" class="connection">正在确认账号状态</span></footer>
  <div class="workspace-utilities" id="workspaceUtilities" role="group" aria-label="页面工具"></div>
</main>
<script src="assets/ui.js?v=__ASSET_VERSION__"></script>
<script src="assets/uplot.min.js?v=__ASSET_VERSION__"></script>
<script>
const problems=__HOT100_PROBLEMS__;
const guestAuth=window.InterviewForgeGuestAuth;
let authStatus='checking';
let currentUser=null;
const state={online:false,data:{summary:{today_viewed:0,today_rounds:0,completed_problems:0,total_rounds:0,active_days:0},problems:{},days:[],recent:[]},daily:{summary:{due:0,overdue:0,problems:0,overdue_problems:0,contents:0,overdue_contents:0,upcoming_review:{total:0,days:[]}},problems:[],contents:[]},settings:{},pinnedTomorrow:{}};
const grid=document.getElementById('grid');
const empty=document.getElementById('empty');
const search=document.getElementById('search');
const category=document.getElementById('category');
const status=document.getElementById('status');
const progressLanguage=document.getElementById('progressLanguage');
const solutionLanguages=new Map(Array.from(progressLanguage.options).filter(option=>option.value).map(option=>[option.value,option.text]));
function languageLabel(key){
  if(key==='unknown')return '未注明语言';
  return solutionLanguages.get(key)||key.charAt(0).toUpperCase()+key.slice(1);
}
let preferredProgressLanguage='';
function rememberProgressLanguage(){
  preferredProgressLanguage=progressLanguage.value;
  if(dashboardSessionKey){
    try{localStorage.setItem('forge-progress-language:'+dashboardSessionKey,preferredProgressLanguage)}catch(_error){}
  }
}
function updateProgressLanguages(){
  const extra=Object.keys(state.data.language_summary||{}).filter(key=>!solutionLanguages.has(key)).sort();
  while(progressLanguage.options.length>solutionLanguages.size+1)progressLanguage.remove(progressLanguage.options.length-1);
  extra.forEach(key=>progressLanguage.add(new Option(languageLabel(key),key)));
  progressLanguage.value=preferredProgressLanguage;
  if(progressLanguage.selectedIndex<0)progressLanguage.selectedIndex=0;
}
const difficulty=document.getElementById('difficulty');
const sortOrder=document.getElementById('sortOrder');
const PAGE_SIZE=24;
let visibleLimit=PAGE_SIZE;
let catalogSignature='';
let catalogCompact=false;
const resultCount=document.getElementById('resultCount');
const navMore=document.getElementById('navMore');
const toast=document.getElementById('toast');
const reviewList=document.getElementById('reviewList');
const reviewSummary=document.getElementById('reviewSummary');
const pickCard=document.getElementById('pickCard');
const weakList=document.getElementById('weakList');
const leetcodeSyncBtn=document.getElementById('leetcodeSyncBtn');
const leetcodeSyncModal=document.getElementById('leetcodeSyncModal');
const leetcodeSyncDialog=document.getElementById('leetcodeSyncDialog');
const leetcodeSyncTitle=document.getElementById('leetcodeSyncTitle');
const leetcodeSyncMessage=document.getElementById('leetcodeSyncMessage');
const leetcodeSyncConnect=document.getElementById('leetcodeSyncConnect');
const leetcodeSyncClose=document.getElementById('leetcodeSyncClose');
const leetcodeSyncDone=document.getElementById('leetcodeSyncDone');
let leetcodeSyncInFlight=false;
let pickRequestSerial=0;
let leetcodeSyncReturnFocus=null;
document.addEventListener('click',event=>{
  if(navMore.open&&!navMore.contains(event.target))navMore.open=false;
});
navMore.addEventListener('focusout',event=>{
  if(event.relatedTarget&&!navMore.contains(event.relatedTarget))navMore.open=false;
});
navMore.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&navMore.open){
    navMore.open=false;
    navMore.querySelector('summary').focus();
  }
});
function fetchWithTimeout(input,options,timeout=12000){
  const controller=new AbortController();
  const request=Object.assign({},options||{},{signal:controller.signal});
  const timer=setTimeout(()=>controller.abort(),timeout);
  return fetch(input,request).finally(()=>clearTimeout(timer));
}
function authenticatedFetch(input,options,feature){
  return guestAuth.request(input,options,feature).catch(error=>{
    if(error&&error.category==='unauthorized')paintAuthState(guestAuth.getState());
    throw error;
  });
}
async function requireAuthenticated(feature){
  try{await guestAuth.requireUser(feature);return true}
  catch(error){
    if(error&&error.code==='AUTH_REQUIRED')return false;
    showToast(error&&error.message||'暂时无法确认登录状态，请稍后重试','error');
    return false;
  }
}
function paintAuthState(session){
  authStatus=session&&session.status||'error';
  currentUser=session&&session.user||null;
  document.body.classList.remove('auth-checking','is-authenticated','is-guest','auth-error');
  document.body.classList.add(authStatus==='authenticated'?'is-authenticated':authStatus==='guest'?'is-guest':'auth-error');
  const guestMode=document.getElementById('guestMode');
  guestMode.hidden=authStatus==='authenticated';
  const current=location.pathname+location.search+location.hash;
  document.getElementById('guestLoginLink').href=guestAuth.authHref('/pages/login.html',current);
  document.getElementById('guestRegisterLink').href=guestAuth.authHref('/pages/register.html',current);
  document.getElementById('guestModeTitle').textContent=authStatus==='error'?'登录状态暂未确认':'游客模式';
  document.getElementById('guestModeCopy').textContent=authStatus==='error'
    ?'仍可浏览题解和搜索。请检查网络后刷新，以恢复账号功能。'
    :'可直接查看全部题解，登录后可保存学习进度。';
  if(authStatus==='authenticated'){
    if(!state.online)document.getElementById('connection').textContent='账号已登录，正在连接学习服务';
  }else{
    state.online=false;
    document.getElementById('connection').classList.remove('online');
    document.getElementById('connection').textContent=authStatus==='error'?'账号状态未确认 · 阅读不受影响':'游客模式 · 阅读不受影响';
    document.getElementById('lcStatus').textContent='力扣：登录后可同步';
  }
  renderCards();
  updateOnlineControls();
}
function updateOnlineControls(){
  const enabled=authStatus==='authenticated'&&state.online;
  status.disabled=!enabled;
  progressLanguage.disabled=!enabled||!state.data.language_summary;
  document.querySelectorAll('[data-online-action]').forEach(control=>{control.disabled=!enabled});
  document.querySelectorAll('[data-mark]').forEach(control=>{control.disabled=!enabled});
}
function setLeetcodeSyncBusy(busy){
  leetcodeSyncInFlight=busy;
  leetcodeSyncBtn.disabled=busy;
  leetcodeSyncBtn.setAttribute('aria-busy',busy?'true':'false');
  leetcodeSyncBtn.textContent=busy?'同步中…':'一键同步';
}
function openLeetcodeSyncModal(kind,title,message,showConnect=false){
  leetcodeSyncReturnFocus=navMore.open?navMore.querySelector('summary'):document.activeElement;
  navMore.open=false;
  leetcodeSyncDialog.classList.toggle('is-success',kind==='success');
  leetcodeSyncDialog.classList.toggle('is-error',kind==='error');
  leetcodeSyncTitle.textContent=title;
  leetcodeSyncMessage.textContent=message;
  leetcodeSyncConnect.hidden=!showConnect;
  leetcodeSyncModal.hidden=false;
  requestAnimationFrame(()=>leetcodeSyncClose.focus());
}
function closeLeetcodeSyncModal(){
  if(leetcodeSyncModal.hidden)return;
  leetcodeSyncModal.hidden=true;
  const target=leetcodeSyncReturnFocus;
  leetcodeSyncReturnFocus=null;
  if(target&&typeof target.focus==='function')target.focus();
}
async function leetcodeSyncRequest(path,options){
  const response=await authenticatedFetch(path,options||{},'同步力扣');
  const data=await response.json().catch(()=>({}));
  if(!response.ok){
    const error=new Error(data.error||'请求未完成');
    error.category=String(data.error_category||'');
    error.status=response.status;
    throw error;
  }
  return data;
}
function leetcodeSyncSummary(data){
  const seen=Number(data.submissions_seen||0);
  const added=Number(data.submissions_added||0);
  const solvedAdded=Number(data.solved_added||0);
  const warningCount=Array.isArray(data.sync_errors)?data.sync_errors.length:0;
  const partial=Boolean(data.partial||data.degraded);
  let text=`${partial?'同步部分完成':'同步成功'}。本次处理 ${seen} 条提交，新增 ${added} 条记录。`;
  if(solvedAdded)text+=` 另补充 ${solvedAdded} 条已解决记录。`;
  const updatedProblems=Number(data.review_problems_updated||0);
  if(updatedProblems)text+=` 已更新 ${updatedProblems} 道题的复习计划。`;
  if(warningCount)text+=` 有 ${warningCount} 项暂未读取，可稍后再次同步。`;
  if(data.has_more&&Number.isSafeInteger(Number(data.next_offset)))text+=' 还有更早的历史提交未读取，建议到力扣连接页做一次全量同步。';
  return text;
}
function leetcodeSyncCursorKey(full){return 'forge_leetcode_sync_offset_'+(full?'full':'incremental');}
function leetcodeSyncCursor(full){
  if(!full)return 0;
  try{
    const value=Number(sessionStorage.getItem(leetcodeSyncCursorKey(full))||0);
    return Number.isSafeInteger(value)&&value>=0?value:0;
  }catch(_){return 0;}
}
function saveLeetcodeSyncCursor(full,data){
  try{
    if(!full){sessionStorage.removeItem(leetcodeSyncCursorKey(false));return;}
    const next=Number(data&&data.next_offset);
    if(data&&data.has_more&&Number.isSafeInteger(next)&&next>0)sessionStorage.setItem(leetcodeSyncCursorKey(full),String(next));
    else sessionStorage.removeItem(leetcodeSyncCursorKey(full));
  }catch(_){/* sessionStorage may be unavailable; the next run safely starts at zero. */}
}
function showLeetcodeSyncError(error){
  const category=String(error&&error.category||'');
  if(category==='not_configured'){
    openLeetcodeSyncModal('error','尚未连接力扣','请先前往力扣连接页面填写 LEETCODE_SESSION。',true);
    return;
  }
  if(category==='session_invalid'){
    openLeetcodeSyncModal('error','力扣会话已失效','LEETCODE_SESSION 已过期或无效，请前往力扣连接页面更新 LEETCODE_SESSION。',true);
    return;
  }
  if(Number(error&&error.status)===401){
    openLeetcodeSyncModal('error','登录状态已失效','当前网站登录状态已失效，请刷新页面并重新登录。');
    return;
  }
  if(category==='sync_in_progress'){
    openLeetcodeSyncModal('error','同步正在进行','已有力扣同步任务运行中，请等待当前任务完成后再试。');
    return;
  }
  const message=category==='provider_blocked'
    ?'力扣暂时拒绝了本次连接，请稍后重试；如持续失败，请联系管理员。'
    :'同步暂时失败，请检查网络后重试；如持续失败，请联系管理员。';
  openLeetcodeSyncModal('error','同步失败',message);
}
async function runLeetcodeIncrementalSync(){
  if(leetcodeSyncInFlight)return;
  if(!await requireAuthenticated('同步力扣'))return;
  const full=false;
  setLeetcodeSyncBusy(true);
  try{
    const connection=await leetcodeSyncRequest('/api/leetcode/status',{cache:'no-store'});
    if(!connection.credentials_saved){
      const error=new Error('not configured');error.category='not_configured';throw error;
    }
    if(!connection.connected){
      const error=new Error('connection unavailable');
      error.category=['expired','anonymous','no-session'].includes(String(connection.reason||''))?'session_invalid':String(connection.reason||'provider_unavailable');
      throw error;
    }
    const start=await leetcodeSyncRequest('/api/leetcode/sync',{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({full,async:true,offset:full?leetcodeSyncCursor(true):0})
    });
    if(!start.task_id)throw new Error('task unavailable');
    const deadline=Date.now()+180000;
    while(true){
      if(Date.now()>deadline){const error=new Error('sync timeout');error.category='timeout';throw error;}
      await new Promise(resolve=>setTimeout(resolve,1000));
      const task=await leetcodeSyncRequest('/api/leetcode/sync/status?task_id='+encodeURIComponent(start.task_id),{cache:'no-store'});
      if(task.running)continue;
      const result=task.result||{};
      if(task.partial||result.partial){
        saveLeetcodeSyncCursor(full,result);
        announceProgressUpdate();
        await refresh();
        openLeetcodeSyncModal('success','同步部分完成',leetcodeSyncSummary(result),Boolean(result.has_more));
        return;
      }
      if(task.error){
        const error=new Error('sync failed');
        error.category=String(task.error_category||'server_error');
        throw error;
      }
      saveLeetcodeSyncCursor(full,result);
      announceProgressUpdate();
      await refresh();
      openLeetcodeSyncModal('success','同步完成',leetcodeSyncSummary(result),Boolean(result.has_more));
      return;
    }
  }catch(error){
    showLeetcodeSyncError(error);
  }finally{
    setLeetcodeSyncBusy(false);
  }
}
leetcodeSyncBtn.addEventListener('click',runLeetcodeIncrementalSync);
leetcodeSyncClose.addEventListener('click',closeLeetcodeSyncModal);
leetcodeSyncDone.addEventListener('click',closeLeetcodeSyncModal);
leetcodeSyncModal.addEventListener('click',event=>{if(event.target===leetcodeSyncModal)closeLeetcodeSyncModal()});
document.addEventListener('keydown',event=>{
  if(leetcodeSyncModal.hidden)return;
  if(event.key==='Escape'){event.preventDefault();closeLeetcodeSyncModal();return}
  if(event.key!=='Tab')return;
  const focusable=[...leetcodeSyncDialog.querySelectorAll('a:not([hidden]),button:not([disabled])')];
  if(!focusable.length)return;
  const first=focusable[0],last=focusable[focusable.length-1];
  if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus()}
  else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus()}
});

[...new Set(problems.map(problem=>problem.category))].forEach(name=>{const option=document.createElement('option');option.value=name;option.textContent=name;category.appendChild(option)});
function esc(value){return String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))}
// toast 变体：成功=绿、失败=红（此前错误也显示绿色，误导用户）
let toastClearTimer=null;
function showToast(message,kind){
  if(window.InterviewForgeUI){window.InterviewForgeUI.showToast(toast,message,kind);return}
  toast.textContent=message;
  toast.className='toast'+(kind==='success'?' success':kind==='error'?' error':'');
  clearTimeout(toastClearTimer);
  if(kind==='success')toastClearTimer=setTimeout(()=>{toast.textContent='';toast.className='toast'},2500);
}
function infoFor(id){return state.data.problems[String(id)]||{rounds:0,last_viewed_at:null,last_completed_at:null,last_activity_at:null}}
function localTime(value){if(!value)return '尚无记录';return InterviewForgeTime.formatDateTime(value,{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})}
function clearSummary(message){
  document.querySelector('.stats').setAttribute('aria-busy',message==='正在读取');
  ['todayViewed','todayRounds','completedCount','totalRounds','acTodayText','acTotalText','streakCount','goalText','progressText','weekSolved','estimatedFinish'].forEach(id=>document.getElementById(id).textContent='—');
  ['streakMessage','weekDelta'].forEach(id=>document.getElementById(id).textContent=message);
  document.getElementById('goalInput').value='';
  document.getElementById('goalInput').placeholder='—';
  document.getElementById('progress').style.width='0%';
  document.getElementById('progressBar').removeAttribute('aria-valuenow');
  document.getElementById('progressBar').setAttribute('aria-valuetext',message);
  document.getElementById('shelfDueLink').textContent='书架待复习 →';
}
function updateSummary(){
  document.querySelector('.stats').setAttribute('aria-busy','false');
  document.getElementById('progressBar').removeAttribute('aria-valuetext');
  const summary=state.data.summary;
  document.getElementById('todayViewed').textContent=summary.today_viewed||0;
  document.getElementById('todayRounds').textContent=summary.today_rounds||0;
  document.getElementById('completedCount').textContent=summary.completed_problems||0;
  // 数字滚动：从上一次的值滚到新值（首次从 0 开始），避免每次刷新都从 0 重滚
  const countUp=(id,target)=>{const el=document.getElementById(id);if(!el)return;
    const from=Number(countUp.lastValues[id]||0);
    countUp.lastValues[id]=target;
    if(matchMedia('(prefers-reduced-motion: reduce)').matches||from===target){el.textContent=target;return}
    const start=performance.now(),dur=300;
    const tick=now=>{const p=Math.min((now-start)/dur,1);const eased=1-Math.pow(1-p,3);
      el.textContent=Math.round(from+(target-from)*eased);if(p<1)requestAnimationFrame(tick)};
    requestAnimationFrame(tick)};
  countUp.lastValues=countUp.lastValues||{};
  countUp('todayViewed',summary.today_viewed);
  countUp('todayRounds',summary.today_rounds);
  countUp('completedCount',summary.completed_problems);
  countUp('totalRounds',summary.total_rounds);
  const subs=(state.data.submissions||{}).summary||{};
  document.getElementById('acTodayText').textContent=`${subs.today_ac||0} / ${subs.today_submits||0}`;
  document.getElementById('acTotalText').textContent=`${subs.total_ac||0} / ${subs.solved_ac||0}`;
  document.getElementById('streakCount').textContent=summary.streak||0;
  document.getElementById('streakMessage').textContent=Number(summary.today_rounds||0)>0?'今天已经完成一轮，继续保持':'今天还没完成一轮，先从一道题开始';
  document.getElementById('goalText').textContent=`${summary.today_rounds||0} / ${summary.daily_goal||3}`;
  document.getElementById('goalInput').value=summary.daily_goal||3;
  const completed=summary.completed_problems;
  const percent=problems.length?Math.round(completed/problems.length*100):0;
  document.getElementById('progress').style.width=`${percent}%`;
  document.getElementById('progressText').textContent=`${completed} / ${problems.length}`;
  document.getElementById('progressBar').setAttribute('aria-valuenow',String(completed));
  document.getElementById('progressBar').setAttribute('aria-valuemax',String(problems.length));

  const activity=state.data.activity||[];
  const solvedOn=day=>Number(day&&day.newly_solved||0);
  const recentWeek=activity.slice(-7).reduce((sum,day)=>sum+solvedOn(day),0);
  const previousWeek=activity.slice(-14,-7).reduce((sum,day)=>sum+solvedOn(day),0);
  const delta=recentWeek-previousWeek;
  document.getElementById('weekSolved').textContent=String(recentWeek);
  const deltaEl=document.getElementById('weekDelta');
  deltaEl.textContent=`较前 7 天 ${delta>0?'+':''}${delta} 题`;
  deltaEl.classList.toggle('positive',delta>0);
  deltaEl.classList.toggle('negative',delta<0);

  const remaining=Math.max(0,problems.length-Number(summary.completed_problems||0));
  const recent28=activity.slice(-28);
  const firstSolved28=recent28.reduce((sum,day)=>sum+solvedOn(day),0);
  const eta=document.getElementById('estimatedFinish');
  if(!remaining){eta.textContent='已完成'}
  else if(firstSolved28>0&&activity.length){
    const daysNeeded=Math.ceil(remaining/(firstSolved28/Math.max(1,recent28.length)));
    const baseDate=String(activity[activity.length-1].date||'');
    const parsed=/^\d{4}-\d{2}-\d{2}$/.test(baseDate)?new Date(baseDate+'T00:00:00Z'):null;
    if(parsed&&!Number.isNaN(parsed.getTime())){
      parsed.setUTCDate(parsed.getUTCDate()+daysNeeded);
      eta.textContent=parsed.toISOString().slice(0,10);
    }else eta.textContent='持续学习中';
  }else eta.textContent='积累首解后估算';
}
function renderReview(){
  const daily=state.daily;
  const items=daily.problems.map(item=>({href:item.note,title:`${item.id}. ${item.title}`,meta:`${item.difficulty||item.category||''} · 已 ${item.rounds} 轮`,due:item.due_date,overdue:item.due_date<daily.today}));
  reviewSummary.textContent=`${daily.summary.problems} 题待复习${daily.summary.overdue_problems?`（逾期 ${daily.summary.overdue_problems}）`:''}`;
  renderReviewForecast(daily.summary.upcoming_review);
  const shelfLink=document.getElementById('shelfDueLink');
  if(shelfLink) shelfLink.textContent=`书架待复习 ${daily.summary.contents||0} 项 →`;
  let contentsBlock='';
  if(state.settings&&state.settings.review_include_contents==='1'&&daily.contents.length){
    contentsBlock=`<details class="shelf-due-fold" open><summary>书架章节 ${daily.contents.length} 项（逾期 ${daily.summary.overdue_contents||0}）</summary><div class="shelf-due-list">${daily.contents.map(item=>`<div class="review-item ${item.due_date<daily.today?'due-overdue':''}"><a href="${esc(item.url)}" target="_blank" rel="noopener noreferrer" title="${esc(item.title)}">${esc(item.module_title)} · ${esc(item.title)}</a><span class="due-badge">${item.due_date<daily.today?`逾期 ${esc(item.due_date)}`:`今日 ${esc(item.due_date)}`}</span></div>`).join('')}</div></details>`;
  }
  reviewList.innerHTML=(items.length?items.map(item=>`<div class="review-item ${item.overdue?'due-overdue':''}"><a href="${esc(item.href)}" target="_blank" rel="noopener noreferrer" title="${esc(item.title)}">${esc(item.title)}</a><span class="due-badge">${item.overdue?`逾期 ${esc(item.due)}`:`今日 ${esc(item.due)}`}</span></div>`).join(''):'<div class="review-empty">今日没有到期的题目，可以学新题或复习其他内容。</div>')+contentsBlock;
}
function renderReviewForecast(forecast){
  const container=document.getElementById('reviewForecast');
  if(!container)return;
  const days=Array.isArray(forecast&&forecast.days)?forecast.days:[];
  const maximum=Math.max(1,...days.map(day=>Number(day.count)||0));
  const total=Number(forecast&&forecast.total)||0;
  container.setAttribute('aria-label',`未来七天预计 ${total} 项复习`);
  container.innerHTML=`<span class="review-forecast-title">未来 7 天 · ${total} 项</span><div class="review-forecast-days">${days.map(day=>{const count=Math.max(0,Number(day.count)||0);const height=count?Math.max(8,Math.round(count/maximum*28)):0;return `<span class="review-forecast-day" title="${esc(day.date)}：${count} 项"><i class="review-forecast-bar" style="--bar-height:${height}px"></i><strong>${count}</strong><span>${esc(String(day.date||'').slice(5))}</span></span>`}).join('')}</div>`;
}
async function loadPick(randomize){
  if(authStatus!=='authenticated'){
    pickCard.innerHTML='<div class="review-empty">登录后查看个性化今日计划。</div>';
    return;
  }
  const requestSerial=++pickRequestSerial;
  try{
    const response=await authenticatedFetch(`/api/plan${randomize?'?count=3&random=1':''}`,{cache:'no-store'},'查看今日计划');
    if(!response.ok)throw new Error('pick failed');
    const plan=await response.json();
    if(requestSerial!==pickRequestSerial)return;
    const reasonLabels={due:'待复习',weak:'薄弱',new:'新题',fresh:'未学习',low:'轮数较少',pinned:'已排期',relearn:'需重学'};
    pickCard.innerHTML=plan.items.length?plan.items.map(item=>`<div class="plan-item"><a href="${esc(item.note)}" target="_blank" rel="noopener noreferrer" title="${esc(item.title)}">${item.id}. ${esc(item.title)}</a><span class="pick-meta"><span class="pill">${esc(item.category)}</span><span class="difficulty-${item.difficulty}">${item.difficulty}</span></span><span class="plan-reason ${item.reason}">${reasonLabels[item.reason]||item.reason}</span></div>`).join(''):'<div class="review-empty">暂无计划项，先完成几轮复习吧。</div>';
  }catch(_){
    if(requestSerial!==pickRequestSerial)return;
    pickCard.innerHTML='<div class="review-empty">计划加载失败，请稍后刷新重试</div>';
  }
}
const markLabels={weak:'薄弱',reviewing:'复习中',mastered:'已掌握'};
function renderWeak(){
  const marks=state.data.marks||{};
  const autoWeak=(state.data.submissions||{}).auto_weak||{};
  const items=problems.filter(p=>marks[String(p.id)]==='weak'||autoWeak[String(p.id)]);
  weakList.innerHTML=items.length?items.map(p=>{
    const manual=marks[String(p.id)]==='weak';
    const auto=!!autoWeak[String(p.id)];
    return `<li><a href="${esc(p.note)}" target="_blank" rel="noopener noreferrer">${p.id}. ${esc(p.title)}</a><span class="muted">${manual?'手动标记':auto?'AC 通过率低于 50%':''}</span>${manual?`<button class="weak-clear" type="button" data-clear="${p.id}">清除标记</button>`:''}</li>`;
  }).join(''):'<li class="history-empty">还没有薄弱题：提交多次后 AC 通过率低于 50% 会自动进入。</li>';
  weakList.querySelectorAll('[data-clear]').forEach(button=>button.addEventListener('click',()=>setMark(Number(button.dataset.clear),'')));
}
function renderHeatmap(){
  const el=document.getElementById('heatmap');
  const days=state.data.activity||[];
  if(!days.length){el.innerHTML='';return}
  const leading=(InterviewForgeTime.weekdayForDate(days[0].date)+6)%7;
  const cells=[...Array.from({length:leading},()=>null),...days];
  const weeks=[];
  for(let i=0;i<cells.length;i+=7)weeks.push(cells.slice(i,i+7));
  while(weeks[weeks.length-1].length<7)weeks[weeks.length-1].push(null);
  el.style.gridTemplateColumns=`max-content repeat(${weeks.length},minmax(9px,1fr))`;
  const monthRow=['<span class="hm-label"></span>'];
  let prevMonth='';
  for(const week of weeks){
    const day=week.find(Boolean);
    const month=day?String(day.date).slice(0,7):'';
    monthRow.push(month&&month!==prevMonth?`<span class="hm-label hm-month">${Number(month.slice(5))}月</span>`:'<span class="hm-label"></span>');
    if(month)prevMonth=month;
  }
  const weekLabels=['一','','三','','五','',''];
  const rows=weeks[0].map((_,row)=>`<span class="hm-label hm-week">${weekLabels[row]||''}</span>`+weeks.map(week=>{
    const day=week[row];
    if(!day)return '<span class="hm-cell"></span>';
    const submits=Number(day.submits||0);
    const level=submits===0?0:submits===1?1:submits<=4?2:submits<=9?3:4;
    const detail=`提交 ${submits} 次${Number(day.viewed||0)?` · 看 ${day.viewed} 题`:''}${Number(day.rounds||0)?` · 完成 ${day.rounds} 轮`:''}`;
    return `<span class="hm-cell level-${level}" data-date="${esc(day.date)}" data-viewed="${esc(day.viewed)}" data-rounds="${esc(day.rounds)}" data-submits="${esc(submits)}" title="${esc(day.date)}：${esc(detail)}" tabindex="-1" role="button" aria-label="查看 ${esc(day.date)} 摘要：${esc(detail)}"></span>`;
  }).join('')).join('');
  el.innerHTML=monthRow.join('')+rows;
  const dateCells=[...el.querySelectorAll('.hm-cell[data-date]')];
  const chronological=[...dateCells].sort((a,b)=>a.dataset.date.localeCompare(b.dataset.date));
  chronological.forEach((cell,index)=>{cell.tabIndex=index===chronological.length-1?0:-1});
  dateCells.forEach(cell=>{
    const show=()=>{document.getElementById('heatmapDetail').textContent=`${cell.dataset.date}：看 ${cell.dataset.viewed} 题 · 完成 ${cell.dataset.rounds} 轮${Number(cell.dataset.submits)?` · 提交 ${cell.dataset.submits} 次`:''}`};
    cell.addEventListener('click',()=>{location.href=`pages/history.html#d-${encodeURIComponent(cell.dataset.date)}`});
    cell.addEventListener('focus',show);
    cell.addEventListener('keydown',event=>{
      const current=chronological.indexOf(cell);
      if(event.key==='Enter'||event.key===' '){event.preventDefault();cell.click();return}
      const delta=event.key==='ArrowRight'?1:event.key==='ArrowLeft'?-1:event.key==='ArrowDown'?7:event.key==='ArrowUp'?-7:0;
      if(delta){event.preventDefault();const next=chronological[Math.max(0,Math.min(chronological.length-1,current+delta))];cell.tabIndex=-1;next.tabIndex=0;next.focus()}
    });
  });
}
let trendChart=null;
let trendWidth=0;
function renderTrend(){
  const days=(state.data.activity||[]).slice(-14);
  const el=document.getElementById('trend');
  if(!el)return;
  if(!window.uPlot){el.innerHTML='<div class="history-empty">趋势图组件未加载</div>';return}
  if(!days.length){el.innerHTML='<div class="history-empty">还没有学习记录，完成几轮后这里会显示趋势。</div>';return}
  try{
    const width=Math.max(240,el.clientWidth||320);
    const cssv=name=>getComputedStyle(document.documentElement).getPropertyValue(name).trim()||'#647188';
      const opts={
      width,height:210,
      legend:{show:true,isolate:false},
      scales:{x:{time:false},y:{min:0}},
      series:[
        {label:'日期'},
        {label:'看题',stroke:cssv('--brand'),width:2,points:{show:false},value:(_u,v)=>v==null?'–':`${v} 题`},
        {label:'完成轮次',stroke:cssv('--success'),width:2,strokeDash:[6,4],points:{show:false},value:(_u,v)=>v==null?'–':`${v} 轮`},
        {label:'提交',stroke:cssv('--danger'),width:2,strokeDash:[2,3],points:{show:false},value:(_u,v)=>v==null?'–':`${v} 次`}
      ],
      axes:[
        {stroke:cssv('--muted'),grid:{stroke:cssv('--line')},values:(_u,vals)=>vals.map(v=>{const d=days[Math.round(v)];return d?d.date.slice(5):''})},
        {stroke:cssv('--muted'),grid:{stroke:cssv('--line')}}
      ],
      cursor:{x:true,y:true}
    };
    const data=[days.map((_,i)=>i),days.map(d=>Number(d.viewed||0)),days.map(d=>Number(d.rounds||0)),days.map(d=>Number(d.submits||0))];
    if(trendChart){
      trendChart.setSize({width,height:210});
      trendChart.setData(data);
      trendWidth=width;
    }else{
      trendChart=new uPlot(opts,data,el);
      trendWidth=width;
      requestAnimationFrame(()=>{if(trendChart)trendChart.redraw()});
    }
  }catch(error){
    el.innerHTML=`<div class="history-empty">趋势图渲染失败：${esc(error.message)}</div>`;
  }
}
function announceProgressUpdate(){
  try{localStorage.setItem('forge-hot100-progress-updated:'+dashboardSessionKey,String(Date.now()))}catch(_){}
}
const acmBank='hot100';
const acmProblemIds=new Set(__ACM_IDS__);
let nativeStatuses=null;
let nativeStatusRequest=0;
function paintNativeStatus(node){
  const problem=nativeStatuses?.[acmBank+'-'+node.dataset.acmProblem];
  const lang=progressLanguage.value;
  const entry=lang?problem?.by_language[lang]:problem;
  const status=entry?.status;
  node.dataset.state=status||'';
  if(nativeStatuses&&lang&&lang!=='python'&&lang!=='java'){
    node.textContent='ACM 支持 Java、Python';
    return;
  }
  const label=status==='accepted'?'已通过':status==='attempted'?'已尝试':'未提交';
  const rounds=entry||lang?' · '+(entry?.rounds||0)+' 轮':'';
  node.textContent=nativeStatuses?'ACM '+(lang?languageLabel(lang)+' ':'')+label+rounds:'';
}
async function refreshNativeStatuses(){
  if(authStatus!=='authenticated')return;
  const request=++nativeStatusRequest;
  try{
    const response=await authenticatedFetch('/api/practice/hot100/status?details=1',{cache:'no-store'},'查看 ACM 记录');
    if(!response.ok)throw new Error('ACM status unavailable');
    const data=await response.json();
    if(request!==nativeStatusRequest)return;
    const changed=nativeStatuses!==null&&JSON.stringify(nativeStatuses)!==JSON.stringify(data.progress);
    nativeStatuses=data.progress||null;
    if(changed)refresh();
  }catch(error){
    if(request!==nativeStatusRequest)return;
    nativeStatuses=null;
  }
  grid.querySelectorAll('[data-acm-problem]').forEach(paintNativeStatus);
}
window.addEventListener('focus',refreshNativeStatuses);
window.addEventListener('pageshow',event=>{if(event.persisted)refreshNativeStatuses()});
window.addEventListener('storage',event=>{if(event.key==='interviewforge.acm.updated')refreshNativeStatuses()});
function renderCards(){
  const query=search.value.trim().toLowerCase();
  const signature=JSON.stringify([query,category.value,difficulty.value,status.value,progressLanguage.value,sortOrder.value]);
  if(signature!==catalogSignature){visibleLimit=PAGE_SIZE;catalogSignature=signature}
  syncCatalogLocation();
  const personal=authStatus==='authenticated'&&state.online;
  const lang=personal?progressLanguage.value:'';
  const scope=lang?languageLabel(lang):'全部语言';
  function progressFor(info){return lang?(info.by_language?.[lang]||{}):info}
  const dueIds=new Set(state.daily.problems.map(item=>String(item.id)));
  const dueOverdue=new Set(state.daily.problems.filter(item=>item.due_date<state.daily.today).map(item=>String(item.id)));
  const marks=state.data.marks||{};
  const autoWeak=(state.data.submissions||{}).auto_weak||{};
  const list=problems.filter(problem=>{
    const rounds=Number(progressFor(infoFor(problem.id)).rounds||0);
    const matchesText=!query||`${problem.id} ${problem.title} ${problem.method}`.toLowerCase().includes(query);
    const matchesCategory=!category.value||problem.category===category.value;
    const isDue=dueIds.has(String(problem.id));
    const mark=marks[String(problem.id)]||(autoWeak[String(problem.id)]?'weak':'');
    const matchesStatus=!personal||!status.value||(status.value==='due'&&isDue)||(status.value==='weak'&&mark==='weak')||(status.value==='new'&&rounds===0)||(status.value==='once'&&rounds===1)||(status.value==='repeat'&&rounds>=2);
    return matchesText&&matchesCategory&&matchesStatus&&(!difficulty.value||problem.difficulty===difficulty.value);
  });
  if(sortOrder.value==='number')list.sort((a,b)=>a.id-b.id);
  if(sortOrder.value==='difficulty'){
    const rank={'简单':0,'中等':1,'困难':2};
    list.sort((a,b)=>rank[a.difficulty]-rank[b.difficulty]||a.id-b.id);
  }
  const hasFilters=!!(query||category.value||difficulty.value||(personal&&(status.value||progressLanguage.value)));
  document.getElementById('resetFilters').hidden=!hasFilters;
  document.getElementById('filterSummary').textContent=hasFilters?'已筛选':sortOrder.selectedOptions[0].textContent;
  grid.classList.toggle('is-compact',catalogCompact);
  const shown=list.slice(0,visibleLimit);
  document.getElementById('catalogPagination').hidden=list.length===0;
  document.getElementById('visibleCount').textContent=`已显示 ${shown.length} / ${list.length} 道`;
  ['loadMore','showAll'].forEach(id=>document.getElementById(id).hidden=shown.length>=list.length);
  grid.innerHTML=shown.map(problem=>{
    const info=infoFor(problem.id);
    const stats=progressFor(info);
    const rounds=Number(stats.rounds||0);
    const note=lang&&solutionLanguages.has(lang)?problem.note+'?lang='+encodeURIComponent(lang):problem.note;
    const isDue=dueIds.has(String(problem.id));
    const overdue=dueOverdue.has(String(problem.id));
    const manualMark=marks[String(problem.id)]||'';
    const autoWeakFlag=!!autoWeak[String(problem.id)];
    const mark=manualMark||(autoWeakFlag?'weak':'');
    const badge=personal&&isDue?`<span class="due-pill ${overdue?'overdue':''}">待复习</span>`:'';
    const acBadge=personal&&stats.ac_submits?`<span class="ac-pill">已 AC</span>`:'';
    const markBadge=personal&&mark?`<span class="mark-pill ${mark}">${markLabels[mark]}</span>`:'';
    const submissionLine=stats.submits
      ?`AC ${stats.ac_submits||0} / 提交 ${stats.submits}（${Math.round((stats.ac_submits||0)/stats.submits*100)}%） · 最近提交 ${localTime(stats.last_submitted_at)}`
      :lang?'尚无该语言提交':`最近：${localTime(info.last_activity_at)}`;
    const nextDue=personal&&info.next_due?` · 本题复习 ${esc(info.next_due)}`:'';
    const placeholder=manualMark?'':'selected';
    const pinnedTomorrow=!!state.pinnedTomorrow[String(problem.id)];
    const roundText=lang&&!stats.submits?'未做':rounds+' 轮';
    const personalStatus=personal?`<span class="round-count">${lang?esc(scope)+' ':''}${roundText}</span>${acBadge}${badge}${markBadge}`:'<span class="entry-jump" aria-hidden="true"></span>';
    const actions=personal
      ?`<div class="card-buttons"><select class="mark-select" data-mark="${problem.id}" aria-label="设置题目状态" ${state.online?'':'disabled'}><option value="__choose__" disabled ${placeholder}>标记…</option><option value="mastered" ${manualMark==='mastered'?'selected':''}>已掌握</option><option value="reviewing" ${manualMark==='reviewing'?'selected':''}>复习中</option><option value="weak" ${manualMark==='weak'?'selected':''}>薄弱</option><option value="clear">清除标记</option></select><button class="mark-action" type="button" data-pin-plan="${problem.id}" ${state.online&&!pinnedTomorrow?'':'disabled'}>${pinnedTomorrow?'已排入明天':'排入明天'}</button></div>`
      :'';
    const activity=personal?`<div class="card-actions"><span class="last-study">${submissionLine}${nextDue}</span>${actions}</div>`:'';
    return `<article class="card ${personal?'':'public'} ${personal&&rounds?'studied':''} ${personal&&isDue?'due':''} ${personal&&overdue?'overdue':''}">
      <div class="card-head">
        <h3><a href="${esc(note)}" data-problem-id="${problem.id}" data-navigation-policy="user-preference" target="_blank" rel="noopener noreferrer"><span class="problem-number">${problem.id}.</span> ${esc(problem.title)}</a></h3>
        ${personalStatus}
      </div>
      <div class="meta"><span class="pill">${esc(problem.category)}</span><span class="difficulty-${problem.difficulty}">${problem.difficulty}</span></div>
      <div class="method">${esc(problem.method)}</div>
      <div class="practice-links">
        <a href="${esc(problem.original)}" target="_blank" rel="noopener noreferrer">力扣原题</a>
        ${acmProblemIds.has(problem.id)?`
          <a href="/books/ai-exam/acm-playground.html?id=${acmBank}-${problem.id}${lang==='java'||lang==='python'?'&amp;lang='+lang:''}" data-navigation-policy="user-preference">本站 ACM</a>
          ${personal?`<span class="native-status" data-acm-problem="${problem.id}"></span>`:''}
        `:''}
      </div>
      ${activity}
    </article>`;
  }).join('');
  resultCount.textContent=list.length===problems.length?`共 ${list.length} 道题`:`筛选结果 ${list.length} 道`;
  grid.querySelectorAll('[data-acm-problem]').forEach(paintNativeStatus);
  document.getElementById('catalogProgress').hidden=!personal;
  if(personal){
    const totals=(lang?state.data.language_summary?.[lang]:state.data.summary)||{};
    document.getElementById('catalogProgressSummary').textContent=`${scope} · 已完成 ${totals.completed_problems||0} / ${problems.length} 题 · 整套 ${totals.total_rounds||0} 轮`;
  }
  empty.hidden=list.length!==0;
  grid.querySelectorAll('[data-mark]').forEach(select=>select.addEventListener('change',()=>{if(select.value==='__choose__')return;setMark(Number(select.dataset.mark),select.value==='clear'?'':select.value)}));
  grid.querySelectorAll('[data-pin-plan]').forEach(button=>button.addEventListener('click',()=>pinPlan(Number(button.dataset.pinPlan))));
}
async function pinPlan(problemId){
  if(!await requireAuthenticated('安排今日计划'))return;
  const key=String(problemId);
  if(state.pinnedTomorrow[key])return;
  const button=grid.querySelector(`[data-pin-plan="${problemId}"]`);
  const previousText=button?button.textContent:'排入明天';
  const previousDisabled=button?button.disabled:!state.online;
  // 乐观反馈：立即呈现排期结果；失败时回滚按钮与本地标记。
  state.pinnedTomorrow[key]=true;
  if(button){button.textContent='已排入明天';button.disabled=true;button.setAttribute('aria-busy','true')}
  try{
    const response=await authenticatedFetch('/api/plan/pin',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({problem_id:problemId})},'安排今日计划');
    const result=await response.json();if(!response.ok)throw new Error(result.error||'排期失败');
    if(button&&button.isConnected){button.removeAttribute('aria-busy')}
    showToast(`已纳入明天计划（${result.for_date}），明天见`,'success');
  }catch(error){
    delete state.pinnedTomorrow[key];
    if(button&&button.isConnected){button.textContent=previousText;button.disabled=previousDisabled;button.removeAttribute('aria-busy')}
    else renderCards();
    showToast(error.message||'排期失败','error');
  }
}
async function setMark(problemId,mark){
  if(!await requireAuthenticated('设置学习状态'))return;
  // 乐观更新：先改本地状态立即渲染，失败再回滚（弱网下不再“点→等→变”）
  const key=String(problemId);
  if(!state.data.marks)state.data.marks={};
  const hadPrev=Object.prototype.hasOwnProperty.call(state.data.marks,key);
  const prev=hadPrev?state.data.marks[key]:'';
  if(mark)state.data.marks[key]=mark;else delete state.data.marks[key];
  renderCards();renderWeak();
  try{
    const response=await authenticatedFetch('/api/mark',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({target_type:'problem',target_id:key,mark})},'设置学习状态');
    const result=await response.json();if(!response.ok)throw new Error(result.error||'标记失败');
    await refresh();
  }catch(error){
    if(hadPrev)state.data.marks[key]=prev;else delete state.data.marks[key];
    renderCards();renderWeak();
    showToast(`标记失败：${error.message}`,'error');
  }
}
function downloadText(filename,text,mime){
  const blob=new Blob([text],{type:mime});
  const url=URL.createObjectURL(blob);
  const link=document.createElement('a');
  link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();
  URL.revokeObjectURL(url);
}
async function exportData(kind){
  if(!await requireAuthenticated('导出学习数据'))return;
  try{
    const response=await authenticatedFetch(`/api/export?kind=${kind}`,{cache:'no-store'},'导出学习数据');
    if(!response.ok)throw new Error('导出失败');
    const disposition=response.headers.get('Content-Disposition')||'';
    const star=disposition.match(/filename\*=UTF-8''([^;]+)/i);
    const filename=star?decodeURIComponent(star[1]):(disposition.match(/filename="([^"]+)"/)?.[1]||`hot100-${kind}.txt`);
    if(kind==='db'){
      const blob=await response.blob();
      const url=URL.createObjectURL(blob);
      const link=document.createElement('a');link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();
      URL.revokeObjectURL(url);
    }else{
      downloadText(filename,await response.text(),response.headers.get('Content-Type')||'text/plain');
    }
    showToast(`已导出 ${filename}`,'success');
  }catch(error){showToast(`导出失败：${error.message}`,'error')}
}
async function saveGoal(){
  if(!await requireAuthenticated('保存每日目标'))return;
  const value=String(Math.max(1,Math.min(50,Number(document.getElementById('goalInput').value)||3)));
  const summary=state.data.summary;
  const prevGoal=summary.daily_goal;
  summary.daily_goal=Number(value);
  updateSummary();
  try{
    const response=await authenticatedFetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:'daily_goal_rounds',value})},'保存每日目标');
    if(!response.ok)throw new Error('保存失败');
    await refresh();
    showToast(`每日目标已设为 ${value} 轮`,'success');
  }catch(error){
    summary.daily_goal=prevGoal;
    updateSummary();
    showToast(`保存失败：${error.message}`,'error');
  }
}
function render(){updateSummary();renderReview();renderWeak();renderHeatmap();renderTrend();renderCards()}
document.getElementById('pickAgain').addEventListener('click',()=>loadPick(true));
document.querySelectorAll('[data-export]').forEach(button=>button.addEventListener('click',()=>exportData(button.dataset.export)));
document.getElementById('goalInput').addEventListener('change',saveGoal);
const MOCK_SESSION_KEY='forge-mock-session-v1';
let mockState=null;let mockTimerId=null;let mockInFlight=false;
function persistMockState(){
  if(!mockState)return;
  try{sessionStorage.setItem(MOCK_SESSION_KEY,JSON.stringify({version:1,problemIds:mockState.problems.map(item=>Number(item.id)),index:mockState.index,done:mockState.done,skip:mockState.skip,startedAt:mockState.startedAt,deadline:mockState.deadline}))}catch(_error){}
}
function clearMockSession(){try{sessionStorage.removeItem(MOCK_SESSION_KEY)}catch(_error){}}
function setMockActive(active){document.getElementById('mockAbandon').hidden=!active;document.getElementById('mockStart').textContent=active?'重新开始模拟':'开始模拟'}
function restoreMockSession(){
  let saved;
  try{saved=JSON.parse(sessionStorage.getItem(MOCK_SESSION_KEY)||'null')}catch(_error){clearMockSession();return}
  if(!saved||saved.version!==1||!Array.isArray(saved.problemIds)||!saved.problemIds.length||saved.problemIds.length>20){clearMockSession();return}
  const byId=new Map(problems.map(item=>[Number(item.id),item]));
  const restored=saved.problemIds.map(id=>byId.get(Number(id)));
  const validIds=new Set(saved.problemIds.map(Number));
  const validList=value=>Array.isArray(value)?value.filter(id=>validIds.has(Number(id))).map(Number):[];
  const index=Number(saved.index),startedAt=Number(saved.startedAt),deadline=Number(saved.deadline);
  if(restored.some(item=>!item)||!Number.isInteger(index)||index<0||index>=restored.length||!Number.isFinite(startedAt)||!Number.isFinite(deadline)){clearMockSession();return}
  mockState={problems:restored,index,done:validList(saved.done),skip:validList(saved.skip),startedAt,deadline,finished:false};
  if(deadline<=Date.now()){mockState.finished=true;mockFinish(true);return}
  document.getElementById('mockSettings').open=false;
  document.getElementById('mockReport').innerHTML='';
  document.getElementById('mockStatus').textContent=`已恢复进行中的模拟 · ${restored.length} 题`;
  setMockActive(true);mockTick();mockRender();mockTimerId=setInterval(mockTick,1000);
}
function mockTick(){
  if(!mockState)return;
  const left=mockState.deadline-Date.now();
  if(left<=0){clearInterval(mockTimerId);mockState.finished=true;mockFinish(true);return}
  const s=Math.max(0,Math.floor(left/1000));
  const timer=document.getElementById('mockTimer');
  timer.textContent=`${Math.floor(s/60)}:${String(s%60).padStart(2,'0')}`;
  timer.classList.toggle('urgent',s<=60);
}
function mockRequestUrl(){
  const count=Number(document.getElementById('mockCount').value);
  const category=document.getElementById('mockCategory').value;
  const difficulty=document.getElementById('mockDifficulty').value;
  // 抽题范围 → scope + days 两个后端参数
  const scopeRaw=document.getElementById('mockScope').value;
  const scopeMap={today:['recent',1],recent:['recent',3],recent7:['recent',7],stale:['stale',3],unseen:['unseen',3],all:['all',3]};
  const [scope,days]=scopeMap[scopeRaw]||['all',3];
  const language=scope==='unseen'?document.getElementById('mockLanguage').value:'';
  return `/api/mock?count=${count}&category=${encodeURIComponent(category)}&difficulty=${encodeURIComponent(difficulty)}&scope=${scope}&days=${days}&language=${encodeURIComponent(language)}`;
}
let mockPreviewSequence=0;
async function updateMockPool(){
  const sequence=++mockPreviewSequence;
  const unseen=document.getElementById('mockScope').value==='unseen';
  document.getElementById('mockLanguage').disabled=!unseen;
  document.getElementById('mockLanguageHint').textContent=unseen&&document.getElementById('mockLanguage').value?'排除该语言已有提交/尝试记录的题目（包括 AC 和 WA）；其他语言、仅浏览和未知语言记录不排除。历史未记录语言的提交无法归属，请先同步可用的提交记录。':'不限语言保留原有浏览与完成记录范围；选择「从未做过的」可按语言筛选。';
  const output=document.getElementById('mockPool');
  if(!document.getElementById('mockSettings').open)return;
  if(!document.body.classList.contains('is-authenticated')){output.textContent='登录后可查看可抽题数';return}
  output.textContent='正在计算可抽题数…';
  try{
    const response=await authenticatedFetch(mockRequestUrl()+'&preview=1',{cache:'no-store'},'查看模拟题目范围');
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||'读取失败');
    if(sequence!==mockPreviewSequence)return;
    output.textContent=data.scope_pool?`当前可抽 ${data.scope_pool} 题，本次将抽 ${data.count} 题`:'当前可抽 0 题，请更换语言、专题、难度或抽题范围';
  }catch(error){if(sequence===mockPreviewSequence)output.textContent='可抽题数读取失败，请调整设置重试'}
}
document.getElementById('mockSettings').addEventListener('toggle',updateMockPool);
['mockCount','mockCategory','mockDifficulty','mockScope','mockLanguage'].forEach(id=>document.getElementById(id).addEventListener('change',updateMockPool));
async function mockStart(){
  if(mockInFlight)return;
  if(!await requireAuthenticated('使用限时模拟'))return;
  // 进行中的模拟不能被静默丢弃：先确认，再开新的一卷
  if(mockState&&!mockState.finished&&!window.confirm('当前有一次进行中的模拟，开始新模拟将放弃本次进度。继续吗？'))return;
  mockInFlight=true;
  if(mockState&&!mockState.finished){mockState.finished=true;clearInterval(mockTimerId);mockState=null;clearMockSession()}
  const minutes=Number(document.getElementById('mockMinutes').value);
  document.getElementById('mockStatus').textContent='组卷中…';
  try{
    const response=await authenticatedFetch(mockRequestUrl(),{cache:'no-store'},'使用限时模拟');
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||'组卷失败');
    mockState={problems:data.problems,index:0,done:[],skip:[],startedAt:Date.now(),deadline:Date.now()+minutes*60000,finished:false};
    persistMockState();setMockActive(true);document.getElementById('mockSettings').open=false;
    // 状态条显示：题数 · 时长 · 范围（候选池大小 / 本轮重复题数）
    const scopeLbl=data.scope_label&&data.scope!=='all'?` · ${data.scope_label}（候选 ${data.scope_pool}）`:'';
    const repeatLbl=data.repeated_count>0?` · 重复 ${data.repeated_count}`:'';
    document.getElementById('mockStatus').textContent=`${data.count} 题 · ${minutes} 分钟${scopeLbl}${repeatLbl}`;
    document.getElementById('mockReport').innerHTML='';
    mockTimerId=setInterval(mockTick,1000);mockTick();mockRender();
  }catch(error){
    if(!mockState)setMockActive(false);
    // 范围太窄导致无题时，给出可操作的替代建议，而不是干巴巴的报错
    const msg=error.message||'组卷失败';
    if(/没有可用|没有匹配/.test(msg)){
      document.getElementById('mockStatus').textContent=`${msg}。换个范围试试：近 7 天学过的 / 全部题目`;
    }else{
      document.getElementById('mockStatus').textContent=`组卷失败：${msg}`;
    }
  }
  finally{mockInFlight=false}
}
function mockRender(){
  if(!mockState)return;
  const list=document.getElementById('mockList');
  const current=mockState.problems[mockState.index];
  // 模拟题在新标签页以一次性参数进入自测模式；从书架或搜索进入不受影响。
  const mockHref=`${current.note}${current.note.indexOf('?')>=0?'&':'?'}selftest=1`;
    list.innerHTML=`<div class="mock-item"><a class="mock-problem-link" href="${esc(mockHref)}" target="_blank" rel="noopener noreferrer" data-navigation-policy="new-tab">${current.id}. ${esc(current.title)}</a><span class="pick-meta"><span class="pill">${esc(current.category)}</span><span class="difficulty-${current.difficulty}">${current.difficulty}</span></span><div class="mock-actions"><button class="mock-btn skip" type="button" data-mock="skip">跳过</button><button class="mock-btn" type="button" data-mock="done">完成</button></div></div><p class="review-empty">第 ${mockState.index+1} / ${mockState.problems.length} 题，点击完成或跳过进入下一题。</p>`;
  list.querySelector('[data-mock="done"]').addEventListener('click',()=>{mockState.done.push(current.id);mockNext()});
  list.querySelector('[data-mock="skip"]').addEventListener('click',()=>{mockState.skip.push(current.id);mockNext()});
}
function mockNext(){
  if(!mockState)return;
  mockState.index+=1;
  if(mockState.index>=mockState.problems.length){clearInterval(mockTimerId);mockState.finished=true;mockFinish(false)}else{persistMockState();mockRender()}
}
function mockAbandon(ask=true){
  if(!mockState||!ask||window.confirm('确定放弃这次模拟？当前完成/跳过记录只保存在此标签页，不会计入真实刷题记录。')){
    clearInterval(mockTimerId);mockTimerId=null;clearMockSession();mockState=null;
    document.getElementById('mockList').innerHTML='';document.getElementById('mockTimer').textContent='';document.getElementById('mockTimer').classList.remove('urgent');
    document.getElementById('mockReport').innerHTML='<div class="mock-report">本次模拟已放弃，模拟结果不会计入真实学习记录。</div>';
    document.getElementById('mockStatus').textContent='模拟已放弃';setMockActive(false);
  }
}
async function mockFinish(timeout){
  if(!mockState)return;
  const used=Math.round((Date.now()-mockState.startedAt)/1000);
  const report=document.getElementById('mockReport');
  report.innerHTML=`<div class="mock-report"><strong>模拟结束</strong><br>完成 ${mockState.done.length} 题 · 跳过 ${mockState.skip.length} 题 · 用时 ${Math.floor(used/60)} 分 ${used%60} 秒${timeout?'（时间到）':''}</div>`;
  document.getElementById('mockList').innerHTML='';
  document.getElementById('mockTimer').textContent='';
  document.getElementById('mockTimer').classList.remove('urgent');
  document.getElementById('mockStatus').textContent=`完成 ${mockState.done.length} / ${mockState.problems.length}`;
  if(mockState.done.length){
    showToast(`模拟完成 ${mockState.done.length} 题；真实 AC 会自动计入轮次`,'success');
  }
  mockState=null;mockTimerId=null;clearMockSession();setMockActive(false);
}
document.getElementById('mockStart').addEventListener('click',mockStart);
document.getElementById('mockAbandon').addEventListener('click',()=>mockAbandon());
window.addEventListener('beforeunload',event=>{if(mockState&&!mockState.finished){event.preventDefault();event.returnValue='模拟面试仍在进行，离开将中断当前页面。'}});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&mockState)mockTick()});
document.getElementById('serverRetry').addEventListener('click',()=>refresh());
[...new Set(problems.map(problem=>problem.category))].forEach(name=>{const option=document.createElement('option');option.value=name;option.textContent=name;document.getElementById('mockCategory').appendChild(option)});
window.addEventListener('resize',()=>{
  if(!trendChart||!state.data.activity)return;
  const el=document.getElementById('trend');
  const width=Math.max(240,el.clientWidth||320);
  if(Math.abs(width-trendWidth)>1){trendChart.setSize({width,height:210});trendWidth=width;}
});
async function updateLcStatus(){
  const el=document.getElementById('lcStatus');
  if(!el)return;
  if(authStatus!=='authenticated'){
    el.textContent='力扣：登录后可同步';
    return;
  }
  try{
    const response=await authenticatedFetch('/api/leetcode/status',{cache:'no-store'},'查看力扣连接');
    const data=await response.json();
    if(!response.ok)throw new Error();
      if(data.credentials_saved){
      if(data.connected){el.textContent=`力扣：已连接 ${data.user_name}`;}
      else{el.innerHTML='力扣：<a href="pages/leetcode-connect.html" target="_blank" rel="noopener noreferrer" style="color:var(--danger)">会话已失效，点击重新获取</a>';}
      }else{
      el.innerHTML='力扣：<a href="pages/leetcode-connect.html" target="_blank" rel="noopener noreferrer">未连接</a>';
    }
  }catch(error){
    el.textContent=error&&error.category==='unauthorized'?'力扣：登录后可同步':'力扣：检测失败';
  }
}
// 离线错误态：断网时不能把故障渲染成“正常空态”（假空卡会让用户以为无事可做）。
// 采用 cockpit 的模块级失败范式：明确报错 + 重试入口；题网格不渲染假数据。
function renderOfflineErrors(){
  clearSummary('未读取 · 请重试');
  document.getElementById('catalogPagination').hidden=true;
  document.getElementById('catalogProgress').hidden=true;
  // 四处错误态统一“明确文案 + 重试按钮”，交互保持一致。
  // InterviewForgeUI.renderError 已经自己绑定重试；不要再对同一按钮额外 wireRetry，
  // 否则一次点击会触发两次 refresh。
  if(window.InterviewForgeUI){
    InterviewForgeUI.renderError(reviewList,'暂时无法读取今日待复习，请检查网络后','重试',()=>refresh());
    InterviewForgeUI.renderError(pickCard,'计划暂时无法加载，请检查网络后','重试',()=>refresh());
    InterviewForgeUI.renderError(grid,'暂时无法读取题目数据，请检查网络后','重试',()=>refresh());
  }else{
    reviewList.innerHTML='<div class="review-empty">暂时无法读取今日待复习，请检查网络后<button class="round-button" type="button" data-retry>重试</button></div>';
    pickCard.innerHTML='<div class="review-empty">计划暂时无法加载，请检查网络后<button class="round-button" type="button" data-retry>重试</button></div>';
    grid.innerHTML='<div class="empty">暂时无法读取题目数据，请检查网络后<button class="round-button" type="button" data-retry>重试</button></div>';
  }
  weakList.innerHTML='<li class="history-empty">暂时无法读取薄弱清单，请检查网络后<button class="round-button" type="button" data-retry>重试</button></li>';
  const weakRetry=weakList.querySelector('[data-retry]');
  if(weakRetry)weakRetry.addEventListener('click',()=>refresh());
  empty.hidden=true;
  document.getElementById('reviewSummary').textContent='读取失败';
}
let refreshSerial=0;
async function refresh(){
  if(authStatus!=='authenticated'){
    paintAuthState(guestAuth.getState());
    return;
  }
  const serial=++refreshSerial;
  try{
    const bootstrapResponse=await authenticatedFetch('/api/bootstrap',{cache:'no-store'},'查看学习进度');
    if(!bootstrapResponse.ok)throw new Error('database unavailable');
    const boot=await bootstrapResponse.json();
    if(serial!==refreshSerial)return;
    state.data=boot.dashboard;
    state.daily=boot.daily;
    state.settings=boot.settings;
    updateProgressLanguages();
    state.online=true;
    document.getElementById('connection').classList.add('online');
    document.getElementById('connection').textContent='学习服务已连接';
    document.getElementById('serverNotice').hidden=true;
  }catch(error){
    if(serial!==refreshSerial)return;
    if(error&&error.category==='unauthorized'){
      paintAuthState(guestAuth.getState());
      return;
    }
    state.online=false;
    document.getElementById('connection').classList.remove('online');
    document.getElementById('connection').textContent='暂时无法连接学习服务';
    document.getElementById('serverNotice').hidden=false;
  }
  if(serial!==refreshSerial)return;
  updateLcStatus();
  if(state.online)render();else renderOfflineErrors();
  updateOnlineControls();
  maybeNotify();
  // SW 首次激活窗口可能吞掉 #锚点 的原生滚动：首次数据就绪后补一次（仅一次，
  // 避免后续标记/保存触发的 refresh 反复拉回锚点位置）
  if(!anchorScrollRetry.done&&location.hash&&state.online){
    anchorScrollRetry.done=true;
    let targetId='';
    try{targetId=decodeURIComponent(location.hash.slice(1))}catch(_error){targetId=location.hash.slice(1)}
    const target=document.getElementById(targetId);
    if(target)target.scrollIntoView({block:'start'});
  }
}
const anchorScrollRetry={done:false};
if('serviceWorker' in navigator&&location.protocol.startsWith('http')){
  window.addEventListener('load',()=>{
    navigator.serviceWorker.register('/service-worker.js',{updateViaCache:'none'}).then(reg=>{
      const activateWaiting=()=>{if(reg.waiting)reg.waiting.postMessage({type:'SKIP_WAITING'});};
      activateWaiting();
      reg.addEventListener('updatefound',()=>{
        const worker=reg.installing;
        if(!worker)return;
        worker.addEventListener('statechange',()=>{if(worker.state==='installed')activateWaiting();});
      });
      reg.update().catch(()=>{});
    }).catch(()=>{});
  });
}
let lastNotifyDate='';
function maybeNotify(){
  if(!('Notification' in window)||Notification.permission!=='granted'||!state.online)return;
  const daily=state.daily||{summary:{due:0,overdue:0}};
  if(!daily.summary.due||lastNotifyDate===daily.today)return;
  lastNotifyDate=daily.today;
  try{new Notification('Interview Forge',{body:`今日待复习 ${daily.summary.due} 项${daily.summary.overdue?`（逾期 ${daily.summary.overdue}）`:''}，去复习吧`})}catch(_){}
}
// 通知按钮三态：刷新后不再“永远回到未开启”。denied 时给出自助引导，
// 再点也不再发起注定被拒的权限请求。
(function initRemindButton(){
  if(!('Notification' in window))return;
  const button=document.getElementById('remindButton');
  if(Notification.permission==='granted')button.textContent='复习提醒已开启';
  else if(Notification.permission==='denied')button.textContent='提醒已被浏览器拒绝';
})();
document.getElementById('remindButton').addEventListener('click',async()=>{
  if(!('Notification' in window)){showToast('当前浏览器不支持通知','error');return}
  if(Notification.permission==='denied'){
    showToast('通知权限已被拒绝：请点浏览器地址栏左侧的网站设置，把“通知”改为允许后刷新页面','error');
    return;
  }
  let permission;
  try{permission=await Notification.requestPermission();}catch(error){showToast('通知权限请求失败，请检查浏览器设置','error');return}
  document.getElementById('remindButton').textContent=permission==='granted'?'复习提醒已开启':'提醒被拒绝';
  if(permission==='granted'){showToast('复习提醒已开启，刷新页面后会通知待复习项','success');maybeNotify()}
});
let searchRenderTimer;
search.addEventListener('input',()=>{
  clearTimeout(searchRenderTimer);
  searchRenderTimer=setTimeout(renderCards,150);
});
progressLanguage.addEventListener('change',rememberProgressLanguage);
[category,difficulty,sortOrder,status,progressLanguage].forEach(control=>control.addEventListener('change',renderCards));
window.addEventListener('storage',event=>{
  if(dashboardSessionKey&&event.key==='forge-hot100-progress-updated:'+dashboardSessionKey)refresh();
});

// Public filters live in the URL; the language filter is stored separately for each account.
function readCatalogLocation(){
  const params=new URLSearchParams(location.search);
  search.value=params.get('q')||'';
  for(const [control,key] of [[category,'topic'],[difficulty,'difficulty'],[sortOrder,'sort']]){
    const value=params.get(key)||'';
    control.value=[...control.options].some(option=>option.value===value)?value:control.options[0].value;
  }
}
function syncCatalogLocation(){
  const url=new URL(location.href);
  for(const [key,value] of [['q',search.value.trim()],['topic',category.value],['difficulty',difficulty.value],['sort',sortOrder.value==='topic'?'':sortOrder.value]]){
    if(value)url.searchParams.set(key,value);else url.searchParams.delete(key);
  }
  if(url.href!==location.href)try{history.replaceState(history.state,'',url)}catch(_error){}
}
function resetCatalog(){
  search.value='';category.value='';difficulty.value='';status.value='';progressLanguage.value='';sortOrder.value='topic';
  rememberProgressLanguage();
  visibleLimit=PAGE_SIZE;renderCards();search.focus({preventScroll:true});
}
function setCatalogView(compact){
  catalogCompact=compact;
  grid.classList.toggle('is-compact',compact);
  document.getElementById('cardView').setAttribute('aria-pressed',String(!compact));
  document.getElementById('compactView').setAttribute('aria-pressed',String(compact));
  try{localStorage.setItem('forge-catalog-view',compact?'list':'cards')}catch(_error){}
}
function expandCatalog(all){
  const previous=grid.children.length;
  visibleLimit=all?problems.length:visibleLimit+PAGE_SIZE;
  renderCards();
  const firstNew=grid.children[previous]?.querySelector('a');
  if(firstNew)firstNew.focus({preventScroll:true});
}
document.getElementById('resetFilters').addEventListener('click',resetCatalog);
document.getElementById('emptyReset').addEventListener('click',resetCatalog);
document.getElementById('loadMore').addEventListener('click',()=>expandCatalog(false));
document.getElementById('showAll').addEventListener('click',()=>expandCatalog(true));
document.getElementById('cardView').addEventListener('click',()=>setCatalogView(false));
document.getElementById('compactView').addEventListener('click',()=>setCatalogView(true));
window.addEventListener('popstate',()=>{readCatalogLocation();renderCards()});
document.addEventListener('keydown',event=>{
  if(event.key!=='/'||event.ctrlKey||event.metaKey||event.altKey||event.target.closest('input,textarea,select,[contenteditable="true"]')||!leetcodeSyncModal.hidden)return;
  event.preventDefault();document.getElementById('problemGrid').scrollIntoView({block:'start'});search.focus({preventScroll:true});
});
const LAST_OPENED_KEY='forge-last-opened-problem-v1';
function renderResume(){
  let id;try{id=Number(localStorage.getItem(LAST_OPENED_KEY))}catch(_error){}
  const problem=problems.find(item=>Number(item.id)===id);
  document.getElementById('resumeStrip').hidden=!problem;
  if(!problem)return;
  const link=document.getElementById('resumeProblem');
  link.href=problem.note;link.textContent=`继续阅读：${problem.id}. ${problem.title} →`;
}
grid.addEventListener('click',event=>{
  const link=event.target.closest('[data-problem-id]');if(!link)return;
  try{localStorage.setItem(LAST_OPENED_KEY,link.dataset.problemId)}catch(_error){}
  renderResume();
});
document.getElementById('clearResume').addEventListener('click',()=>{
  try{localStorage.removeItem(LAST_OPENED_KEY)}catch(_error){}
  document.getElementById('resumeStrip').hidden=true;
  const browse=document.querySelector('.hero-cta');
  const focusTarget=browse.getClientRects().length?browse:document.querySelector('.study-nav a[href="#problemGrid"]');
  focusTarget.focus({preventScroll:true});
});
window.addEventListener('storage',event=>{if(event.key===LAST_OPENED_KEY)renderResume()});
let sectionNavFrame=0;
let sectionNavPinned=null;
function activateSectionLink(active){
  const nav=active?.closest('.study-nav');
  const previous=nav?.querySelector('[aria-current="location"]');
  if(!nav||previous===active)return;
  previous?.removeAttribute('aria-current');
  active.setAttribute('aria-current','location');
  const navBounds=nav.getBoundingClientRect();
  const itemBounds=active.getBoundingClientRect();
  if(itemBounds.left<navBounds.left)nav.scrollLeft+=itemBounds.left-navBounds.left-5;
  if(itemBounds.right>navBounds.right)nav.scrollLeft+=itemBounds.right-navBounds.right+5;
}
document.querySelectorAll('.study-nav a[href^="#"]').forEach(link=>link.addEventListener('click',()=>{
  sectionNavPinned=link;
  activateSectionLink(link);
}));
function releaseSectionNavPin(){sectionNavPinned=null}
function updateSectionNav(){
  sectionNavFrame=0;
  const links=[...document.querySelectorAll('.study-nav a[href^="#"]')];
  const visible=links.map(link=>({link,target:document.querySelector(link.getAttribute('href'))})).filter(item=>item.target&&item.target.getClientRects().length);
  if(sectionNavPinned&&visible.some(item=>item.link===sectionNavPinned)){
    activateSectionLink(sectionNavPinned);
    return;
  }
  sectionNavPinned=null;
  const nav=links[0]?.parentElement;
  const stickyTop=nav?parseFloat(getComputedStyle(nav).top)||0:0;
  const sectionThreshold=Math.max(100,stickyTop+(nav?.offsetHeight||0)+16);
  const reached=visible.filter(item=>item.target.getBoundingClientRect().top<=sectionThreshold).sort((a,b)=>b.target.getBoundingClientRect().top-a.target.getBoundingClientRect().top);
  const atBottom=innerHeight+scrollY>=document.documentElement.scrollHeight-2;
  let hashId='';try{hashId=location.hash.length>1?decodeURIComponent(location.hash.slice(1)):''}catch(_error){}
  const hashItem=atBottom?visible.find(item=>{const rect=item.target.getBoundingClientRect();return item.target.id===hashId&&rect.bottom>0&&rect.top<innerHeight}):null;
  const active=hashItem?.link||reached[0]?.link||(atBottom?visible.at(-1)?.link:null)||links[0];
  activateSectionLink(active);
}
function scheduleSectionNav(){if(!sectionNavFrame)sectionNavFrame=requestAnimationFrame(updateSectionNav)}
window.addEventListener('scroll',scheduleSectionNav,{passive:true});
window.addEventListener('resize',scheduleSectionNav);
function selectSectionFromHash(){
  sectionNavPinned=[...document.querySelectorAll('.study-nav a[href^="#"]')].find(link=>link.hash===location.hash)||null;
  scheduleSectionNav();
}
window.addEventListener('hashchange',selectSectionFromHash);
window.addEventListener('wheel',releaseSectionNavPin,{passive:true});
window.addEventListener('touchstart',releaseSectionNavPin,{passive:true});
document.addEventListener('pointerdown',event=>{if(!event.target.closest('.study-nav'))releaseSectionNavPin()},true);
window.addEventListener('keydown',event=>{if(['ArrowUp','ArrowDown','PageUp','PageDown','Home','End',' '].includes(event.key))releaseSectionNavPin()});
document.addEventListener('interviewforge:auth-change',scheduleSectionNav);
selectSectionFromHash();
readCatalogLocation();
try{setCatalogView(localStorage.getItem('forge-catalog-view')==='list')}catch(_error){}
renderResume();
clearSummary('正在读取');

let dashboardSessionKey='';
function activateAuthSession(session){
  if(!session||session.status==='checking')return;
  const key=session.status==='authenticated'?String(session.user&&(session.user.id||session.user.username)||'authenticated'):'';
  const changed=key!==dashboardSessionKey;
  if(changed){
    clearSummary('正在读取');
    ++nativeStatusRequest;
    nativeStatuses=null;
    ++refreshSerial;
    state.online=false;
    status.value='';
    preferredProgressLanguage='';
    if(key){
      try{preferredProgressLanguage=localStorage.getItem('forge-progress-language:'+key)||''}catch(_error){}
    }
    progressLanguage.selectedIndex=0;
    state.pinnedTomorrow={};
  }
  dashboardSessionKey=key;
  paintAuthState(session);
  if(session.status!=='authenticated'){
    if(mockTimerId)clearInterval(mockTimerId);
    mockTimerId=null;mockState=null;
    return;
  }
  if(!changed)return;
  restoreMockSession();
  refreshNativeStatuses();
  refresh();
  loadPick(false);
}
document.addEventListener('interviewforge:auth-change',event=>{
  if(event&&event.detail&&event.detail.status!=='checking')activateAuthSession(event.detail);
});
renderCards();
guestAuth.ready().then(activateAuthSession).catch(error=>{
  paintAuthState({status:'error',reason:error&&error.message||'session_check_failed'});
  renderCards();
});
</script>
</body>
</html>
