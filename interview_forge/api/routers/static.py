"""Authenticated static/Web-root routes.

This replaces the old handler's static catch-all in the FastAPI runtime.  It
keeps the same path gate and widget injection but never invokes StudyHandler.
"""
from __future__ import annotations
from interview_forge.core.roles import has_admin_role

import hashlib
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from interview_forge.analytics.cache import invalidate_learning_caches
from interview_forge.api.support import current_user, error_response, user_db
from interview_forge.core.paths import ROOT
from interview_forge.core.research_readers import DOCUMENTS, READER_ROOT, link_readers
from interview_forge.core.web_access import (
    canonical_url_path,
    hot200_demo_embed_url,
    is_admin_path,
    is_public_get,
    is_sensitive_path,
    target_relative_path,
    uses_navigation_only,
)
from interview_forge.services.catalog import load_library_manifest
from interview_forge.services.study import record_content_view, record_view
from scripts.build.asset_version import DELIVERED_ASSET_VERSIONS, library_style_version
from scripts.build.reader_fragment_links import restore_aside_ids

router = APIRouter()

# Already-built chapters must move off immutable browser-cache entries as well.
_READER_RESOURCE_TAG = re.compile(rb"<!--.*?-->|<script\b[^>]*>.*?</script\s*>|<link\b[^>]*>", re.I | re.S)
_READER_ASSET_VERSIONS = {k.encode(): v.encode() for k, v in DELIVERED_ASSET_VERSIONS.items()}
_READER_ASSET_VERSION = re.compile(
    rb"""(\s(?:href|src)\s*=\s*["'](?:(?:/library)?/|(?:\.\.?/)*)assets/("""
    + b"|".join(map(re.escape, _READER_ASSET_VERSIONS))
    + rb""")\?v=)([\w.-]+)"""
)

def _version_reader_resource(match: re.Match[bytes]) -> bytes:
    tag = match[0]
    if tag.startswith(b"<!--"):
        return tag
    start, end, contents = tag.partition(b">")
    def version(m: re.Match[bytes]) -> bytes:
        if m[2] == b"library.css":
            return m[1] + library_style_version(m[3].decode("ascii")).encode("ascii")
        return m[1] + _READER_ASSET_VERSIONS[m[2]]

    return _READER_ASSET_VERSION.sub(version, start) + end + contents

_WIDGET_STYLES = (f"/assets/ai-launcher.css?v={DELIVERED_ASSET_VERSIONS['ai-launcher.css']}",)
_TOC_SCRIPT = "/assets/toc-scroll.js?v=9"
_WIDGET_SCRIPTS = (
    "/assets/time-utils.js?v=2",
    "/assets/navigation-policy.js?v=2",
    "/assets/role-display.js?v=1", f"/assets/auth-widget.js?v={DELIVERED_ASSET_VERSIONS['auth-widget.js']}",
    f"/assets/feedback-widget.js?v={DELIVERED_ASSET_VERSIONS['feedback-widget.js']}",
    f"/assets/theme-toggle.js?v={DELIVERED_ASSET_VERSIONS['theme-toggle.js']}",
    f"/assets/ai-page-context.js?v={DELIVERED_ASSET_VERSIONS['ai-page-context.js']}",
    f"/assets/ai-launcher.js?v={DELIVERED_ASSET_VERSIONS['ai-launcher.js']}",
)
_AUTH_WIDGET_SKIP = {"/pages/login.html", "/pages/register.html", "/pages/forgot-password.html", "/pages/account.html", "/pages/admin.html", "/pages/ai-assistant.html"}
_FEEDBACK_WIDGET_SKIP = {"/pages/login.html", "/pages/register.html", "/pages/forgot-password.html", "/pages/account.html", "/pages/admin.html", "/pages/ai-assistant.html"}
_AI_LAUNCHER_SKIP = {"/pages/login.html", "/pages/register.html", "/pages/forgot-password.html", "/pages/account.html", "/pages/admin.html", "/pages/ai-assistant.html"}
_RESEARCH_APPS = ("/library/ai-employment-research/", "/library/communications-research/", "/research/market/", "/research/autumn-2027/")


# 内容页 404 的品牌化兜底页：只给浏览器（Accept: text/html）返回；
# API/程序化请求仍拿 JSON。页面内联样式，避免依赖任何需登录或缓存的资源。
_NOT_FOUND_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>页面不存在 · Interview Forge</title>
<style>
:root{color-scheme:light dark}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f3f5fa;color:#172033;font:15px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;text-align:center}
@media(prefers-color-scheme:dark){body{background:#0f131b;color:#edf2fb}}
.box{max-width:460px;margin:24px;padding:44px 34px;border:1px solid rgba(100,113,136,.28);border-radius:18px;background:rgba(255,255,255,.72)}
@media(prefers-color-scheme:dark){.box{background:rgba(24,30,41,.72)}}
h1{margin:0 0 6px;font-size:44px;letter-spacing:-.02em;color:#5654d4}
p{margin:0 0 22px;color:#647188}
nav{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
nav a{padding:9px 16px;border:1px solid rgba(100,113,136,.32);border-radius:10px;color:inherit;text-decoration:none}
nav a:hover{border-color:currentColor;text-decoration:underline}
nav a:focus-visible{outline:3px solid currentColor;outline-offset:3px}
@media(prefers-color-scheme:dark){h1{color:#bbb8ff}p{color:#b8c4d5}}
@media(max-width:420px){.box{margin:12px;padding:28px 20px}nav a{min-height:44px;box-sizing:border-box}}
</style>
</head>
<body>
<main class="box">
  <h1>404</h1>
  <p>要找的页面不存在，或已被移动。可以从这里继续：</p>
  <nav>
    <a href="/cockpit.html">学习中控台</a>
    <a href="/index.html">学习面板</a>
    <a href="/library/search.html">全文搜索</a>
  </nav>
</main>
</body>
</html>
"""


def _not_found_response(request: Request, decoded: str) -> Response:
    """HTML 请求给品牌 404 页，API/脚本请求保持 JSON 错误体。"""
    accepts_html = "text/html" in (request.headers.get("accept") or "").lower()
    if accepts_html and not decoded.startswith("/api/"):
        return HTMLResponse(_NOT_FOUND_PAGE, status_code=404, headers=_security_headers("404.html"))
    return error_response("Not Found", 404)


def _sensitive(path: str) -> bool:
    return is_sensitive_path(path)


def _security_headers(path: str) -> dict[str, str]:
    suffix = path.split("?", 1)[0].lower()
    if path == "/books/ai-exam/practice-meta.json":
        # A single 620KB metadata file is fetched by every practice page.
        # Allow a short private cache instead of forcing a full re-download.
        cache = "private, max-age=300"
    elif suffix.endswith((".html", ".json", ".webmanifest")):
        cache = "no-store"
    elif suffix.endswith((".css", ".js")):
        # Every reviewed script/style is referenced with a ?v= release token
        # (DELIVERED_ASSET_VERSIONS).  Revalidating each one on every page open
        # costs a round trip per asset on high-latency links, so let the
        # browser reuse them for a day; a release changes the URL.
        cache = "public, max-age=86400"
    elif suffix.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico", ".woff", ".woff2", ".ttf", ".mp4")):
        cache = "public, max-age=2592000"  # 30 天；文件名含路径 hash，暂不用 immutable
    else:
        cache = "no-store"
    return {
        "Cache-Control": cache,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy-Report-Only": (
            "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; "
            "font-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'self'; form-action 'self'"
        ),
    }


def _widget_tags(body: bytes, scripts, styles) -> bytes:
    style_html = b"" if b"ai-launcher.css" in body else "".join(
        f'<link rel="stylesheet" data-interviewforge-ai href="{style}">'
        for style in styles
    ).encode()
    script_html = "".join(
        f'<script src="{script}" defer data-interviewforge-ai></script>'
        for script in scripts
        if script.rsplit("/", 1)[-1].split("?", 1)[0].encode() not in body
    ).encode()
    return style_html + script_html


def private_reader_widget_tags(body: bytes) -> bytes:
    # Keep the reader's fixed chapter controls accessible. Both widgets need
    # the shared session API, but the account pill would cover “next chapter”.
    scripts = tuple(s + "&amp;ui=session" if s.startswith("/assets/auth-widget.") else s
                    for s in _WIDGET_SCRIPTS if s.startswith((
                        "/assets/auth-widget.", "/assets/feedback-widget.", "/assets/ai-",
                        "/assets/theme-toggle.",
                    )))
    return _widget_tags(body, (*scripts, _TOC_SCRIPT), _WIDGET_STYLES)


def _inject_html(path: str, body: bytes, *, embedded: bool = False) -> bytes:
    if path.startswith(("/books/company-solutions/", "/books/hot100/03-题解/")):
        body = restore_aside_ids(body)
    if b"assets/" in body and b"?v=" in body:
        body = _READER_RESOURCE_TAG.sub(_version_reader_resource, body)
    if path.startswith(("/library/ai-employment-research/", "/library/communications-research/")) or path == "/library/hot200-extra/index.html":
        body = link_readers(path, body)
    if path.startswith(_RESEARCH_APPS):
        # Keep the standalone application's theme and Worker lifecycle intact.
        # Inject at delivery time so the supplied package hashes remain valid.
        navigation = (
            '<nav aria-label="就业研究导航" style="display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;min-height:44px;padding:8px clamp(16px,3vw,48px);font:14px/1.6 system-ui">'
            '<a href="/library/index.html" style="color:inherit">← 返回学习书架</a>'
            '<a href="/research/autumn-2027/" style="color:inherit">2027 届秋招实况 · 11 月 20 日</a>'
            '<a href="/research/market/" style="color:inherit">广覆盖就业研究</a>'
            '<a href="/research/jobs/" style="color:inherit">历史：AI 就业数据台</a>'
            '<a href="/research/communications/" style="color:inherit">历史：通信工程专题</a></nav>'
        ).encode("utf-8")
        if path.startswith("/library/communications-research/"):
            body = body.replace(b'href="data/communications.sqlite"', b'href="data/communications.sqlite.zip"')
            body = body.replace("SQLite分析数据库</a>".encode(), "SQLite分析数据库（ZIP）</a>".encode())
        if path.startswith("/research/market/"):
            # The public analysis export is separate from application databases.
            body = body.replace(b"data/jobs.sqlite", b"data/jobs.sqlite.zip")
            body = body.replace(b">SQLite</a>", ">SQLite（ZIP）</a>".encode())
        elif path.startswith("/research/autumn-2027/"):
            # Save the supplied JSON rather than navigating away from the report.
            body = re.sub(rb'(<a\b[^>]*\bhref=[\x22\x27]data/[^\x22\x27]+\.json[\x22\x27])', rb'\1 download', body)
        else:
            scope = "通信工程与通信专业组" if path.startswith("/library/communications-research/") else "AI应用与智能体开发"
            links = (
                '<p data-research-upgrade style="display:flex;flex-wrap:wrap;gap:12px;font:14px/1.7 system-ui">'
                '<a href="/research/market/report.html">阅读广覆盖版研究结论</a>'
                f'<a href="/research/market/?scope={quote(scope)}">在广覆盖版筛选岗位 →</a></p>'
            ).encode()
            for marker in (
                b'<section id="explore" class="tab-panel" role="tabpanel" hidden>',
                b'<section id="research" class="tab-panel" role="tabpanel" hidden>',
                '<h2 id="filterHeading">专业与学生入口筛选</h2>'.encode(),
                '<h2>研究结论</h2>'.encode(),
            ):
                body = body.replace(marker, marker + links)
        start = body.find(b"<body")
        end = body.find(b">", start) if start >= 0 else -1
        if path.startswith("/library/communications-research/reports/"):
            # These standalone exports use HTML's implicit head/body. Insert
            # the reader shell before main without modifying the source package.
            main = body.find(b"<main")
            if main >= 0:
                style = b'<link rel="stylesheet" href="/assets/research-report.css?v=20261118-layout">'
                return body[:main] + style + navigation + body[main:]
        return body[:end + 1] + navigation + body[end + 1:] if end >= 0 else body
    navigation_only = uses_navigation_only(path)
    embedded_assistant = path == "/pages/ai-assistant.html" and embedded
    # ?embedded=1：页面被本站 iframe 内嵌（如“重要通知”壳页的子页）。此时只保留导航策略，
    # 认证胶囊/反馈球/AI 启动器均不注入，否则外层壳页与 iframe 内会各有一套 fixed
    # 定位控件，在右下角叠成两层。
    if embedded and not embedded_assistant:
        navigation_only = True
    scripts = ("/assets/navigation-policy.js?v=2",) if navigation_only else tuple(
        script for script in _WIDGET_SCRIPTS
        if not (
            (script.startswith("/assets/auth-widget") and (path in _AUTH_WIDGET_SKIP or embedded_assistant))
            or (script.startswith("/assets/feedback-widget") and (path in _FEEDBACK_WIDGET_SKIP or embedded_assistant))
            or (script.startswith("/assets/theme-toggle") and path == "/books/ai-exam/acm-playground.html")
        )
    )
    if path in _AI_LAUNCHER_SKIP or navigation_only:
        scripts = tuple(script for script in scripts if not any(
            marker in script for marker in ("ai-page-context.js", "ai-launcher.js")
        ))
    if path.startswith("/books/ai-exam/"):
        scripts = scripts + ("/assets/practice-bridge.js?v=5",)
    if path.startswith("/library/"):
        scripts = scripts + (
            _TOC_SCRIPT,
            "/assets/search-target.js?v=2",
        )
    elif path.startswith("/books/"):
        # Search results also cover Hot 100 / AI Exam pages; highlight the
        # matched keyword there too (no reading-position resume on those pages).
        scripts = scripts + ("/assets/search-target.js?v=2",)
        if b"sol-rail-right" in body:
            scripts += (_TOC_SCRIPT,)
    styles = () if path in _AI_LAUNCHER_SKIP or navigation_only else _WIDGET_STYLES
    widget = _widget_tags(body, scripts, styles)
    icon_html = b""
    if b"rel=\"icon\"" not in body and b"rel='icon'" not in body:
        icon_html = (
            b'<link rel="icon" href="/assets/icons/icon.svg" type="image/svg+xml">'
            b'<link rel="apple-touch-icon" href="/assets/icons/icon-180.png">'
        )
    head_extra = b""
    if path.startswith("/library/"):
        # Search result navigation uses ?q=...; clear the old reading position
        # before the chapter page's inline restore script runs so the keyword
        # target has priority over "resume last position".
        head_extra = b'<script>(function(){try{var q=new URLSearchParams(location.search).get("q");if(!q)return;var m=location.pathname.match(/^\\/library\\/([^/]+)\\/chapter-(\\d+)\\.html$/);if(!m)return;var keys=[m[1]+":"+m[2],m[1]+":"+m[1]+":"+m[2]];var raw=localStorage.getItem("readingPos:v1");if(!raw)return;var all=JSON.parse(raw),changed=false;keys.forEach(function(k){if(all&&Object.prototype.hasOwnProperty.call(all,k)){delete all[k];changed=true;}});if(changed)localStorage.setItem("readingPos:v1",JSON.stringify(all));}catch(e){}})();</script>'
    if path.startswith("/books/hot100/05-可视化/") or path == "/docs/面试准备/项目面试报告.html":
        version = DELIVERED_ASSET_VERSIONS["teaching-surface.css"]
        head_extra += f'<link rel="stylesheet" href="/assets/teaching-surface.css?v={version}">'.encode()
    head_marker = b"</head>"
    head_index = body.lower().find(head_marker)
    if head_index >= 0 and (icon_html or head_extra):
        body = body[:head_index] + icon_html + head_extra + body[head_index:]
    marker = b"</body>"
    index = body.lower().rfind(marker)
    return body[:index] + widget + body[index:] if index >= 0 else body + widget


def _record_view(path: str, db_path: Path) -> None:
    try:
        if path.startswith("/books/hot100/03-题解/") and path.lower().endswith(".html"):
            filename = Path(path).name
            target = (ROOT / path.lstrip("/")).resolve()
            if target.is_file() and str(target).startswith(str(ROOT.resolve())) and record_view(int(filename[:4]), db_path):
                invalidate_learning_caches(db_path)
        route = load_library_manifest().get("routes", {}).get(path)
        if route and record_content_view(str(route["module_id"]), str(route["content_id"]), db_path):
            invalidate_learning_caches(db_path)
    except Exception:
        invalidate_learning_caches(db_path)


@router.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def static_path(request: Request, path: str):
    decoded = canonical_url_path(request.url.path or "/")
    if decoded is None or _sensitive(decoded):
        return _not_found_response(request, decoded or "/")
    # Existing bookmarks for the former custom Hot 100 exercises.
    legacy = re.fullmatch(
        r"/books/hot100/03-题解/(?:18-AI算子与Agent手撕|19-并发与工程手撕)/(900[1-9]|9010)-[^/]+\.html",
        decoded,
    )
    if legacy:
        return RedirectResponse(f"/library/ai-handwriting/chapter-{legacy[1]}.html", status_code=308)
    if re.fullmatch(r"/books/hot100/02-专题/(?:18-AI算子与Agent手撕|19-并发与工程手撕)\.html", decoded):
        return RedirectResponse("/library/ai-handwriting/index.html", status_code=308)
    if decoded == "/library/communications-research/maintained_sources/frontend_src/index.html":
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse("/library/communications-research/index.html" + query, status_code=307,
                                headers={"Cache-Control": "no-store"})
    if decoded in DOCUMENTS and request.query_params.get("download") != "1" and "text/html" in request.headers.get("accept", ""):
        return RedirectResponse(READER_ROOT + DOCUMENTS[decoded] + ".html", status_code=307,
                                headers={"Cache-Control": "no-store", "Vary": "Accept"})
    # Historical aliases retain filters while resolving relative assets against
    # their original package. Only the three reviewed research roots are public.
    for alias, destination in (
        ("/research/jobs", "/library/ai-employment-research/"),
        ("/research/communications", "/library/communications-research/"),
    ):
        if decoded == alias or decoded.startswith(alias + "/"):
            tail = decoded[len(alias):].lstrip("/") or "index.html"
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(destination + quote(tail, safe="/") + query, status_code=307, headers={"Cache-Control": "no-store"})
    if decoded in ("/research/market", "/research/autumn-2027"):
        if not request.url.path.endswith("/"):
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(decoded + "/" + query, status_code=307, headers={"Cache-Control": "no-store"})
        decoded += "/index.html"
    if decoded == "/":
        return RedirectResponse("/cockpit.html", status_code=307, headers={"Cache-Control": "no-store"})
    if decoded.startswith("/api/"):
        return error_response("Not Found", 404)

    target_relative = target_relative_path(ROOT, decoded)
    if target_relative is None or _sensitive(target_relative):
        return _not_found_response(request, decoded)
    user = current_user(request)
    if is_admin_path(decoded) or is_admin_path(target_relative):
        if user is None or not has_admin_role(user):
            return error_response("Forbidden", 403)
    if user is None and not is_public_get(decoded):
        # next 只保留 .html 页面（带上 query，保持与客户端 401 跳转一致的行为）：
        # 否则登录成功后会被带到裸 CSS/JS 资源文件上。
        next_value = ""
        if decoded.lower().endswith(".html"):
            next_value = decoded + (f"?{request.url.query}" if request.url.query else "")
        next_suffix = f"?next={quote(next_value)}" if next_value else ""
        return RedirectResponse(f"/pages/login.html{next_suffix}", status_code=307, headers={"Cache-Control": "no-store"})
    target = (ROOT / decoded.lstrip("/")).resolve()
    if not target.is_file() or not target.is_relative_to(ROOT.resolve()):
        return _not_found_response(request, decoded)
    coach_player = (request.query_params.get("coach") == "1" and request.query_params.get("embed") == "1"
                    and (decoded.startswith("/books/hot100/05-可视化/")
                         or hot200_demo_embed_url(decoded, "1")))
    if user is not None and decoded.lower().endswith(".html") and not coach_player:
        try:
            _record_view(decoded, user_db(user))
        except PermissionError:
            pass  # Serve public content without touching an unverified learning DB.
    if decoded.lower().endswith(".html"):
        demo_embed = hot200_demo_embed_url(decoded, request.query_params.get("embed"))
        embedded = request.query_params.get("embedded") == "1" or (
            demo_embed and request.headers.get("sec-fetch-dest") == "iframe"
        )
        # The public player needs only its own authored scripts and styles. Never inject
        # account, navigation or assistant bridges into the sandbox.
        body = target.read_bytes()
        if not coach_player:
            body = _inject_html(decoded, body, embedded=embedded)
        # HTML 协商缓存：注入后的页面按内容指纹发 ETag，浏览器以 no-cache
        # 回存并在每次导航时重验证（命中即 304，不再全量下载 771 个阅读页）。
        # 注入内容只取决于页面本身，与用户身份无关；_record_view 在上方
        # 已执行，浏览计数不受 304 影响。
        headers = _security_headers(decoded)
        if coach_player:
            # The public player reports its own visible step to its embedding window.
            # No site auth, page context, or bidirectional commands are injected.
            bridge = b'<script defer src="/assets/coach-player-cue.js?v=1"></script>'
            # Coach frames must not reuse a cached pre-isolation reader runtime.
            body = body.replace(b'src="assets/embed-runtime.js"', b'src="assets/embed-runtime.js?coach=3"')
            body = body.replace(b"</body>", bridge + b"</body>", 1)
            headers["Content-Security-Policy"] = (
                "sandbox allow-scripts; default-src 'none'; script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; "
                "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
            )
            headers["Referrer-Policy"] = "no-referrer"
        if demo_embed:
            headers["Vary"] = "Sec-Fetch-Dest"
        headers["Cache-Control"] = "private, no-cache"
        headers["ETag"] = '"' + hashlib.sha256(body).hexdigest()[:32] + '"'
        if headers["ETag"] in (request.headers.get("if-none-match") or ""):
            return Response(status_code=304, headers=headers)
        return Response(content=body, media_type="text/html", headers=headers)
    media_type = None
    if decoded.startswith(_RESEARCH_APPS):
        media_type = {".mjs": "text/javascript", ".json": "application/json", ".gz": "application/gzip", ".zip": "application/zip"}.get(target.suffix.lower())
    return FileResponse(target, media_type=media_type, headers=_security_headers(decoded))


@router.api_route("/{path:path}", methods=["POST", "PUT", "PATCH", "DELETE", "OPTIONS"], include_in_schema=False)
def unknown_method(request: Request, path: str):
    return error_response("Not Found", 404)
