# =============================================================================
# build_library.py —— “学习书架”(Library) 静态站点生成器
#
# 【在构建链中的位置】
#   build_hot100.py 的 build() 末尾用 subprocess 调用本文件(见 build_hot100.py
#   第 1242-1244 行)，因此本文件是“Interview Forge → 书架”流水线的收尾环节：
#   它把 28 门课程模块的 Markdown 源(library_catalog.LIBRARY_MODULES 登记)与
#   Hot 100 题目目录(build_hot100.PROBLEMS)统一整理进 library/ 目录，产出
#   静态页面与离线索引；随后 build_html_site.py 再被调用生成可视化等剩余页面。
#
# 【书架体系数据流：模块登记 → 章节拆分 → 页面生成 → 搜索索引 → 资产版本】
#   1) 登记    ：library_catalog.LIBRARY_MODULES 人工登记“源笔记路径 → 模块
#                id/标题/分类/简介”，Hot 100 模块则由程序从题目目录生成；
#   2) 章节拆分：split_chapters() 按 “##” 二级标题把每份源笔记切成章节；
#   3) 净化    ：normalize_chapter_markdown() 修复阅读副本的结构标记(不改源笔记)，
#                rewrite_local_links() 改写跨模块 .md 互链并把本地图片拷入 assets；
#   4) 渲染    ：render_markdown() 输出 HTML(数学公式、Pygments 高亮、Mermaid 图表)；
#   5) 页面生成：每模块 index.html(模块首页) + chapter-NN.html(章节页) + assets/；
#   6) 搜索索引：search-index.json(离线全文索引) + search.html(客户端评分搜索页)；
#   7) 资产版本：ASSET_VERSION 作为 CSS/JS 链接的 ?v= 参数，改样式后递增即可刷新。
#
# 【与 study_server(学习记录服务)的关系】
#   本文件只生成“静态骨架”。学习进度、轮次、复习到期日期都由运行中的
#   study_server.py 提供(API：/api/library、/api/daily、/api/content/complete、
#   /api/complete)；页面 JS 启动时 fetch 这些接口，连不上时自动降级为
#   “静态浏览模式”(只读展示、按钮禁用)。
#   本文件写出的 library/manifest.json 中的 routes 表，正是 study_server 把
#   请求 URL 反查成 module_id / content_id、再写入 content_events 的关键契约，
#   因此“书架静态页”与“学习记录服务”是单向依赖：页面内容 ← 动态数据。
#
# 【维护提示】本文件只允许“新增注释/新增代码”，所有常量字符串(LIBRARY_CSS、
#   MERMAID_JS、MODULE_PAGE_JS)构建时按原样落盘，改动它们会改变线上产物。
# =============================================================================
from __future__ import annotations

# E402 is intentional: the repository root is added to sys.path before loading
# project-local build modules so this script also works when run by file path.
# ruff: noqa: E402

from datetime import datetime
import hashlib
import html
import json
import os
import re
import shutil

try:  # 图片优化用；缺失时构建仍可进行（图片原样复制）
    from PIL import Image
except ImportError:  # noqa: BLE001
    Image = None

# 截图类 PNG 体积巨大（单张最高 9MB），转 WebP 后约剩 1/10。
# 上限 3000px：实测只有 4 张超过，缩放后 1 倍查看无差异。
_WEBP_EXTS = {".png", ".jpg", ".jpeg"}
_WEBP_MAX_DIM = 3000
_WEBP_QUALITY = 82
# 构建期记录每张 webp 的最终尺寸，供后面给 <img> 补 width/height（消除布局抖动）
_IMAGE_DIMS: dict[str, tuple[int, int]] = {}

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import unquote

# When the build chain invokes this file by path from a subprocess, Python's
# import root is ``scripts/build`` rather than the repository root.  Keep the
# moved package and scripts package importable without changing the CLI.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# ---- 渲染依赖 ----
# markdown：Python-Markdown，负责把章节 Markdown 转 HTML(extra/tables 等扩展)；
# pygments：代码高亮着色，与高亮函数配合产出带 data-lang 的 codehilite 结构。
import markdown
from interview_forge.core.paths import ROOT as HOT100_ROOT
from scripts.build import build_cache, build_hot200_extra, exam_shelf, transformer_labs
from scripts.build.asset_version import ASSET_VERSION, DELIVERED_ASSET_VERSIONS, LIBRARY_CSS_VERSION, LIBRARY_DIAGRAM_CSS_VERSION
from scripts.build.reader_fragment_links import repair_contents
from pygments import highlight as pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound

# ---- 跨模块复用(仅构建期导入，运行期由 study_server 另行读取产物) ----
# build_html_site.render_math_in_markdown：数学公式($$…$$ / $…$)预处理函数，
#   三个构建脚本共用，能正确跳过代码围栏与行内代码里的 $；
# build_hot100.PROBLEMS / repair_indented_headings / safe_name：
#   - PROBLEMS：Hot 100 题目目录(build_hot100 模块级解析结果)——书架把每道题当成
#     一章来登记，因此要求 build_hot100 先于本文件执行(其 build() 末尾调本文件)；
#   - repair_indented_headings：修复“误嵌在列表/缩进块中的标题与代码围栏”，
#     与 build_hot100 共用的净化函数，拆章前先跑一遍，两边对标题的判定一致；
#   - safe_name：把标题里的文件非法字符替换成 “-”，用于生成题解章节文件名；
# library_catalog：人工维护的模块登记表(LIBRARY_MODULES)与 Hot 100 模块占位描述
#   (HOT100_MODULE)，是书架目录结构的唯一事实来源。
from scripts.build.build_html_site import render_math_in_markdown
from scripts.build.build_hot100 import PROBLEMS, repair_indented_headings, safe_name
from scripts.build.library_catalog import HOT100_MODULE, LIBRARY_MODULES, MODULE_ORDER  # noqa: E402

# 并行渲染进程数：8（或按 CPU 核数自动收敛）。章节正文渲染是纯函数
# （render_markdown(text) → str），进程池安全；元数据收集与聚合产物仍串行。
PARALLEL_WORKERS = min(8, os.cpu_count() or 4)


# ---- 目录与版本约定 ----
# HOT100_ROOT：仓库根目录(本文件所在 tools/ 的上一级)，项目代码与产物都挂在它下面，
#   同时是 Interview Forge 站点根，书架链接回站根用相对路径 ../ 本身；
# NOTES_ROOT：书籍笔记源根目录 <仓库根>/books，LIBRARY_MODULES 的 source 相对
#   它解析——全部课程源笔记统一归档在 books/（含 hot100 与单行本）；
# OUTPUT_ROOT：书架产物目录 <仓库根>/library，静态服务器把该目录挂载为 /library；
# ASSET_VERSION：资产版本号。所有页面把样式/脚本链接写成 ?v=ASSET_VERSION，
#   浏览器据此做缓存失效；每次改动 CSS/JS 常量后应递增该值再重新构建
#   (构建命令：tools/build_hot100.py 或直接运行本文件)。
# LIBRARY_STYLE_VERSION：通用书架 CSS 版本；LIBRARY_DIAGRAM_STYLE_VERSION 仅供含图章节刷新。
LIBRARY_STYLE_VERSION = LIBRARY_CSS_VERSION
LIBRARY_DIAGRAM_STYLE_VERSION = LIBRARY_DIAGRAM_CSS_VERSION
LIBRARY_MERMAID_VERSION = "20261010-compact-flowcharts"
NOTES_ROOT = HOT100_ROOT / "books"
OUTPUT_ROOT = HOT100_ROOT / "library"
_GENERATED_CHAPTER_PAGE = re.compile(r"^chapter-\d+\.html$")


def _cleanup_stale_chapter_pages(expected_paths: set[Path]) -> int:
    """Remove only generated chapter-NN pages directly under library modules."""
    output_root = OUTPUT_ROOT.resolve()
    if not output_root.is_dir():
        return 0
    expected = {path.resolve() for path in expected_paths}
    removed = 0
    for module_dir in sorted(output_root.iterdir()):
        if not module_dir.is_dir() or module_dir.resolve().parent != output_root:
            continue
        module_root = module_dir.resolve()
        for candidate in sorted(module_dir.iterdir()):
            if not candidate.is_file() or not _GENERATED_CHAPTER_PAGE.fullmatch(candidate.name):
                continue
            resolved = candidate.resolve()
            if resolved.parent != module_root or resolved in expected:
                continue
            candidate.unlink()
            removed += 1
    return removed


# 书架全局样式常量，构建时写入 library/assets/library.css(见 build() 第 0 步)。
# 字符串内部按区块自组织：根变量与明暗主题 → 通用组件(顶栏/卡片/筛选) →
# 模块首页 → 章节阅读页 → 书架待复习 → Pygments 代码高亮(含 Java 专属配色) →
# Mermaid 图表；字符串内部已有的 /* … */ 就是各区块的分节注释，可顺读。
# 约束：常量内容构建时原样落盘(LIBRARY_CSS.strip() + "\n")，不得在生成时改写。
LIBRARY_CSS = r"""@font-face{font-family:"Inter";src:url("../../assets/fonts/Inter-Variable.woff2") format("woff2");font-weight:100 900;font-style:normal;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:"JetBrains Mono";src:url("../../assets/fonts/JetBrainsMono-Variable.woff2") format("woff2");font-weight:100 800;font-style:normal;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}

:root{color-scheme:light dark;--font-sans:"Inter","PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,-apple-system,"Segoe UI",sans-serif;--font-mono:"JetBrains Mono","Cascadia Code",Consolas,"Microsoft YaHei",monospace;--bg:#edf0f8;--panel:#fff;--soft:#f2f4fb;--text:#172033;--muted:#647188;--line:#d6dded;--brand:#5654d4;--brand-soft:#eeedff;--success:#13764b;--success-soft:#e7f6ee;--warning:#a45a00;--shadow:0 14px 38px rgba(31,42,68,.075);/* ===== 设计令牌（Open Props 风格：间距/字阶/圆角/缓动） ===== */--space-1:4px;--space-2:8px;--space-3:12px;--space-4:16px;--space-5:24px;--space-6:32px;--space-7:48px;--space-8:64px;--fs-0:.8rem;--fs-1:.9rem;--fs-2:1rem;--fs-3:1.1rem;--fs-4:1.25rem;--fs-5:1.5rem;--fs-6:1.8rem;--fs-7:2.2rem;--radius-1:6px;--radius-2:10px;--radius-3:14px;--radius-4:20px;--ease-out:cubic-bezier(.22,1,.36,1);--ease-in-out:cubic-bezier(.65,0,.35,1);
}@media(prefers-color-scheme:dark){:root{--bg:#0f131b;--panel:#181e29;--soft:#141a24;--text:#edf2fb;--muted:#a7b2c4;--line:rgba(148,163,190,.22);--brand:#b2b0ff;--brand-soft:#292955;--success:#79d8a8;--success-soft:#17382b;--warning:#ffc474;--shadow:0 18px 46px rgba(0,0,0,.22)}}
*{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,var(--muted) 45%,transparent) transparent}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--muted) 45%,transparent);border-radius:var(--radius-1);border:2px solid transparent;background-clip:padding-box}
::-webkit-scrollbar-thumb:hover{background:color-mix(in srgb,var(--muted) 72%,transparent);border:2px solid transparent;background-clip:padding-box}
*{box-sizing:border-box}html{background:var(--bg);scroll-behavior:smooth}body{margin:0;color:var(--text);background:radial-gradient(circle at 12% 0%,color-mix(in srgb,var(--brand) 10%,transparent),transparent 34rem),var(--bg);font:16px/1.78 var(--font-sans)}a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}:focus-visible{outline:3px solid color-mix(in srgb,var(--brand) 48%,transparent);outline-offset:3px}.shell{width:calc(100% - 100px);margin:auto;padding:24px 0 56px}.topbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:22px;padding:11px 14px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);box-shadow:0 7px 24px rgba(31,42,68,.045)}.topbar nav{display:flex;gap:10px;flex-wrap:wrap}.brand{color:var(--text);font-weight:750}.topbar-back{display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:8px;border:1px solid var(--line);color:var(--muted);font-size:12.5px;font-weight:600;text-decoration:none;transition:border-color .16s ease,color .16s ease,background-color .16s ease}.topbar-back:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));color:var(--brand);background:var(--brand-soft);text-decoration:none}.hero{margin:30px 0}.hero h1{margin:0;font-size:clamp(30px,4vw,45px);line-height:1.2;letter-spacing:-.025em}.hero p{max-width:720px;margin:10px 0 0;color:var(--muted)}.filters{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 20px}.filters button{padding:7px 11px;border:1px solid var(--line);border-radius:var(--radius-2);color:var(--text);background:var(--panel);cursor:pointer}.filters button.active{border-color:var(--brand);color:var(--brand);background:var(--brand-soft)}.module-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(280px,100%),1fr));gap:14px}.module-card{display:flex;min-width:0;flex-direction:column;padding:17px;border:1px solid var(--line);border-radius:var(--radius-4);background:var(--panel);box-shadow:0 7px 22px rgba(31,42,68,.04)}.module-card h2{margin:0;font-size:18px;line-height:1.45}.module-meta{display:flex;justify-content:space-between;gap:12px;margin:8px 0;color:var(--muted);font-size:13px}.module-icon{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;margin-right:10px;font-size:17px;line-height:1;border-radius:10px;flex:none}
.module-progress-row{display:flex;align-items:center;gap:9px;margin:7px 0 12px}
.module-progress-pct{flex:0 0 34px;color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
.module-note{flex:1 1 auto;min-width:0;color:var(--muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.module-progress{flex:1;height:7px;margin:7px 0 12px;overflow:hidden;border-radius:999px;background:var(--line)}.module-progress span{display:block;height:100%;background:linear-gradient(90deg,var(--brand),var(--success))}.module-link{margin-top:auto}.chapter-layout{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:20px;align-items:start}.chapter-list,.reader,.chapter-side{border:1px solid var(--line);border-radius:var(--radius-4);background:var(--panel);box-shadow:var(--shadow)}.chapter-list{padding:18px}.chapter-list h1{margin:0 0 8px;font-size:28px}.chapter-list>p{color:var(--muted)}.chapters{list-style:none;margin:18px 0 0;padding:0}.chapters li{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:10px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line)}.chapters li:last-child{border-bottom:0}.chapter-no{color:var(--muted);font-variant-numeric:tabular-nums}.rounds{padding:2px 7px;border-radius:999px;color:var(--success);background:var(--success-soft);font-size:12px}.reader{min-width:0;padding:clamp(24px,5vw,52px)}.reader h1{margin:0 0 27px;font-size:clamp(29px,5vw,42px);line-height:1.25}.reader h2{margin:42px 0 16px;padding-bottom:8px;border-bottom:1px solid var(--line);font-size:25px}.reader h3{margin:30px 0 12px;font-size:20px}.reader h4{margin:24px 0 9px;font-size:17px}.reader p{margin:13px 0}.reader ul,.reader ol{padding-left:1.55em}.reader li{margin:5px 0}.reader blockquote{margin:20px 0;padding:12px 16px;border-left:4px solid var(--brand);border-radius:0 10px 10px 0;background:var(--brand-soft)}.reader code{padding:.14em .36em;border-radius:var(--radius-1);color:var(--brand);background:var(--brand-soft);font: .91em/1.5 var(--font-mono);font-variant-ligatures:none}.reader pre{max-width:100%;overflow:auto;padding:17px;border-radius:var(--radius-2);color:#e9edf7;background:#151a24}.reader pre code{padding:0;color:inherit;background:transparent;font-variant-ligatures:none}.reader table{width:100%;border-collapse:collapse;display:block;overflow:auto}.reader th,.reader td{padding:9px 11px;border:1px solid var(--line);text-align:left}.reader img,.reader video{display:block;max-width:100%;height:auto;margin:20px auto;border-radius:var(--radius-2)}.reader math{font-family:"Cambria Math","STIX Two Math",serif;vertical-align:baseline}.plain-math{white-space:nowrap}.plain-math sup,.plain-math sub{font-size:.72em;line-height:0}.math-inline-wrap{display:inline-block;overflow-x:auto;overflow-y:hidden;vertical-align:-.12em;line-height:1.1}.math-display-wrap{display:block;margin:18px 0;padding:12px;overflow:auto;border:1px solid var(--line);border-radius:var(--radius-2);background:var(--soft);text-align:center}.mermaid-diagram{max-width:100%;margin:24px 0;overflow-x:hidden;overflow-y:hidden;border:1px solid color-mix(in srgb,var(--brand) 18%,var(--line));border-radius:var(--radius-3);background:linear-gradient(145deg,color-mix(in srgb,var(--brand) 5%,var(--panel)),var(--panel));box-shadow:0 9px 28px rgba(31,42,68,.05)}.reader pre.mermaid{display:flex;min-height:150px;align-items:center;justify-content:center;margin:0;padding:24px;overflow:visible;border-radius:0;color:var(--text);background:transparent;font-family:inherit;white-space:pre-wrap}.reader pre.mermaid svg{display:block;width:auto;max-width:100%!important;height:auto;margin:auto}.mermaid-diagram.is-rendered .mermaid{white-space:normal}.mermaid-error{display:none;margin:0;padding:12px 16px;border-top:1px solid var(--line);color:var(--warning);background:color-mix(in srgb,var(--warning) 7%,var(--panel));font-size:13px}.mermaid-diagram.is-error .mermaid-error{display:block}.chapter-side{padding:16px}.chapter-side h2{margin:0 0 10px;font-size:16px}.chapter-side p{color:var(--muted);font-size:13px}.complete-button{width:100%;padding:9px 12px;border:1px solid color-mix(in srgb,var(--brand) 34%,var(--line));border-radius:var(--radius-2);color:var(--brand);background:var(--brand-soft);cursor:pointer}.complete-button:disabled{cursor:not-allowed;opacity:.5}.chapter-nav{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-top:34px;padding-top:20px;border-top:1px solid var(--line)}.chapter-nav .nav-toc{padding:6px 12px;border:1px solid color-mix(in srgb,var(--brand) 34%,var(--line));border-radius:var(--radius-1);color:var(--brand);background:var(--brand-soft);font-weight:650}.chapter-nav .nav-toc:hover{text-decoration:none;border-color:var(--brand)}.breadcrumb{display:flex;flex-wrap:wrap;align-items:center;gap:7px;margin:-8px 0 18px;color:var(--muted);font-size:13px}.breadcrumb a{color:var(--brand);font-weight:650}.breadcrumb a:hover{text-decoration:underline}.breadcrumb span[aria-current]{color:var(--text)}.notice{margin:12px 0;padding:10px 12px;border:1px solid color-mix(in srgb,var(--warning) 35%,var(--line));border-radius:var(--radius-2);background:color-mix(in srgb,var(--warning) 7%,var(--panel));font-size:13px}.toast{min-height:24px;margin-top:10px;color:var(--success);font-size:13px}.empty{padding:38px 15px;color:var(--muted);text-align:center}
/* ===== 书架两层导航：学习形态 + 分类胶囊 + 搜索 ===== */
.shelf-nav{margin:0 0 22px}
.track-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-bottom:16px}
.track-card{display:flex;align-items:flex-start;gap:12px;padding:16px 18px;text-align:left;
border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);color:var(--text);
cursor:pointer;font:inherit;transition:border-color .18s var(--ease-out,ease),box-shadow .22s ease,transform .18s ease}
.track-card:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));transform:translateY(-1px);
box-shadow:0 10px 26px color-mix(in srgb,var(--brand) 12%,transparent)}
.track-card.active{border-color:var(--brand);background:var(--brand-soft);box-shadow:0 0 0 1px var(--brand) inset}
.track-ico{flex:none;display:grid;place-items:center;width:40px;height:40px;border-radius:12px;
background:color-mix(in srgb,var(--brand) 11%,transparent);font-size:20px;line-height:1}
.track-body{min-width:0;display:flex;flex-direction:column;gap:3px}
.track-body strong{font-size:15.5px;font-weight:750;line-height:1.4}
.track-desc{color:var(--muted);font-size:12.5px;line-height:1.55}
.track-meta{color:var(--muted);font-size:11.5px;font-variant-numeric:tabular-nums}
.track-card.active .track-meta,.track-card.active .track-desc{color:color-mix(in srgb,var(--brand) 62%,var(--muted))}
.track-go{margin-left:auto;align-self:center;color:var(--muted);font-size:16px}
.track-card.active .track-go{color:var(--brand)}
.shelf-tools{display:flex;flex-direction:column;gap:12px}
.shelf-search{display:block}
.shelf-search input{width:100%;padding:10px 14px;border:1px solid var(--line);border-radius:12px;
background:var(--panel);color:var(--text);font:inherit;font-size:14px}
.shelf-search input:focus{outline:none;border-color:var(--brand);box-shadow:0 0 0 3px color-mix(in srgb,var(--brand) 16%,transparent)}
.chip-row{display:flex;gap:8px;flex-wrap:wrap}.chip-row[hidden]{display:none}
.chip-row button{flex:none;padding:6px 14px;border:1px solid var(--line);border-radius:999px;background:var(--soft);color:var(--text);font:inherit;font-size:13px;font-weight:550;cursor:pointer;display:inline-flex;align-items:center;gap:6px;white-space:nowrap;transition:border-color .16s ease,background-color .16s ease,color .16s ease,box-shadow .16s ease,transform .12s ease}
.chip-row button:hover{border-color:color-mix(in srgb,var(--brand) 42%,var(--line));color:var(--brand);background:color-mix(in srgb,var(--brand) 8%,var(--soft))}
.chip-row button.active{border-color:var(--brand);font-weight:700;background:color-mix(in srgb,var(--brand) 88%,#000);color:#fff;box-shadow:0 4px 14px color-mix(in srgb,var(--brand) 34%,transparent);transform:translateY(-1px)}.chip-row button.active .chip-n{color:rgba(255,255,255,.82)}
.chip-n{font-size:11px;font-weight:700;color:var(--muted);font-variant-numeric:tabular-nums;padding:1px 6px;border-radius:999px;background:color-mix(in srgb,var(--text) 7%,transparent);line-height:1.5}
.chip-row button.active .chip-n{color:color-mix(in srgb,var(--brand) 70%,var(--muted))}
.chip-group{display:contents}
.chip-group[hidden]{display:none}
.shelf-result{margin:0;color:var(--muted);font-size:12.5px;min-height:18px}

/* ===== 章节内容搜索结果 ===== */
.chapter-hits{margin:26px 0 0;padding:18px 20px;border:1px solid var(--line);border-radius:var(--radius-3);
background:var(--panel);box-shadow:0 7px 22px rgba(31,42,68,.04)}
.chapter-hits[hidden]{display:none}
.hits-head{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.hits-head h2{margin:0;font-size:16px;font-weight:750}
.hits-count{color:var(--muted);font-size:12.5px;font-variant-numeric:tabular-nums}
.hits-body{display:flex;flex-direction:column;gap:16px}
.hit-group{border-top:1px solid var(--line);padding-top:12px}
.hit-group:first-child{border-top:0;padding-top:0}
.hit-mod{color:var(--muted);font-size:12px;font-weight:650;margin-bottom:8px;letter-spacing:.01em}
.hit-item{display:flex;flex-direction:column;gap:3px;padding:8px 11px;border-radius:10px;
color:var(--text);text-decoration:none;transition:background-color .16s ease}
.hit-item:hover{background:var(--brand-soft);text-decoration:none}
.hit-title{font-size:14px;font-weight:650;line-height:1.5}
.hit-snip{color:var(--muted);font-size:12.5px;line-height:1.6;overflow:hidden;display:-webkit-box;
-webkit-line-clamp:2;-webkit-box-orient:vertical}
.chapter-hits mark{background:color-mix(in srgb,var(--brand) 22%,transparent);color:inherit;
border-radius:3px;padding:0 1px}
@media(max-width:640px){.chapter-hits{padding:14px}.hit-snip{-webkit-line-clamp:3}}

/* ===== 书架底部：收藏中心入口 ===== */
.fav-entry{margin:30px 0 0;padding-top:22px;border-top:1px solid var(--line)}
.fav-entry-card{display:flex;align-items:center;gap:14px;padding:16px 20px;border:1px solid var(--line);
border-radius:var(--radius-3);background:var(--panel);color:var(--text);text-decoration:none;
transition:border-color .18s ease,box-shadow .22s ease,transform .18s ease}
.fav-entry-card:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));text-decoration:none;
box-shadow:0 10px 26px color-mix(in srgb,var(--brand) 12%,transparent);transform:translateY(-1px)}
.fav-entry-ico{flex:none;display:grid;place-items:center;width:42px;height:42px;border-radius:12px;
background:color-mix(in srgb,var(--brand) 11%,transparent);font-size:20px;line-height:1}
.fav-entry-body{display:flex;flex-direction:column;gap:2px;min-width:0}
.fav-entry-body strong{font-size:15px;font-weight:750;line-height:1.4}
.fav-entry-body span{color:var(--muted);font-size:12.5px;line-height:1.5}
.fav-entry-count{flex:none;padding:2px 10px;border-radius:999px;background:var(--brand-soft);
color:var(--brand);font-size:12px;font-weight:700;font-variant-numeric:tabular-nums}
.fav-entry-go{margin-left:auto;color:var(--muted);font-size:17px}
.fav-entry-card:hover .fav-entry-go{color:var(--brand)}
@media(max-width:600px){.fav-entry-card{padding:14px}}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
@media(max-width:760px){.track-row{grid-template-columns:1fr}.track-card{padding:14px}}

#results.chapter-grid{display:block}
.search-group{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(270px,100%),1fr));gap:13px;margin-bottom:22px}
.search-group-title{grid-column:1/-1}
.search-group-title{margin:0 0 10px;color:var(--muted);font-size:13px;font-weight:700}
mark{background:color-mix(in srgb,var(--brand) 26%,transparent);color:var(--brand);border-radius:3px;padding:0 2px}
.search-note{margin-top:8px!important;padding:8px 12px;border:1px solid color-mix(in srgb,var(--brand) 20%,var(--line));border-radius:var(--radius-1);background:var(--brand-soft);font-size:13px!important;color:var(--muted)!important}.search-note a{color:var(--brand);font-weight:650}.search-kbd{display:inline-block;padding:1px 7px;border:1px solid var(--line);border-bottom-width:2px;border-radius:6px;background:var(--panel);color:var(--muted);font-size:12px;font-family:var(--font-mono,monospace)}@media(max-width:860px){.chapter-layout{grid-template-columns:1fr}.chapter-side{order:-1}.reader{padding:24px}.reader pre.mermaid{padding:18px}}@media(max-width:560px){.shell{width:calc(100% - 20px);padding-top:14px}.chapters li{grid-template-columns:auto minmax(0,1fr)}.rounds{grid-column:2}.topbar{align-items:flex-start}.reader pre.mermaid{min-height:110px;padding:12px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}

/* 表格居中：按内容宽度自适应并居中，宽表内部横向滚动 */
.reader table{width:max-content;max-width:100%;margin:20px auto;border-collapse:collapse;display:block;overflow:auto}

/* Mermaid 统一视觉：普通步骤使用品牌紫，判断节点使用暖色；分组与连线保持中性。 */
:root{--diagram-surface:#fbfcff;--diagram-node:#f1f2ff;--diagram-node-border:#7775dc;--diagram-decision:#fff7e8;--diagram-decision-border:#dfa34c;--diagram-cluster:#f7f9fd;--diagram-cluster-border:#d4dbe7;--diagram-line:#8490a3;--diagram-label-bg:#fbfcff;--diagram-node-text:#344056;--diagram-glow:#f1f2ff}
@media(prefers-color-scheme:dark){:root{--diagram-surface:#1b2230;--diagram-glow:#262c4a;--diagram-node:#263042;--diagram-node-border:#8b88f0;--diagram-decision:#3a2f1e;--diagram-decision-border:#dfa34c;--diagram-cluster:#1f2735;--diagram-cluster-border:#3d4a5e;--diagram-line:#5d6b80;--diagram-label-bg:#1b2230;--diagram-node-text:#dce4f2}}}
.mermaid-diagram{background:radial-gradient(circle at 18% 8%,var(--diagram-glow) 0,transparent 43%),var(--diagram-surface)}
.reader pre.mermaid{color:var(--diagram-node-text)}
.mermaid-diagram[data-diagram-type="flowchart"] .node rect,.mermaid-diagram[data-diagram-type="flowchart"] .node circle,.mermaid-diagram[data-diagram-type="flowchart"] .node ellipse,.mermaid-diagram[data-diagram-type="flowchart"] .node path{fill:var(--diagram-node)!important;stroke:var(--diagram-node-border)!important;stroke-width:1.6px!important}
.mermaid-diagram[data-diagram-type="flowchart"] .node rect{rx:10px;ry:10px}
.mermaid-diagram[data-diagram-type="flowchart"] .node polygon{fill:var(--diagram-decision)!important;stroke:var(--diagram-decision-border)!important;stroke-width:1.7px!important}
.mermaid-diagram[data-diagram-type="flowchart"] .nodeLabel,.mermaid-diagram[data-diagram-type="flowchart"] .label text{color:var(--diagram-node-text)!important;fill:var(--diagram-node-text)!important;font-weight:500}
.mermaid-diagram .flowchart-link{stroke:var(--diagram-line)!important;stroke-width:1.65px!important}
.mermaid-diagram .marker{fill:var(--diagram-line)!important;stroke:var(--diagram-line)!important}
.mermaid-diagram .edgeLabel{color:var(--text)!important;background:var(--diagram-label-bg)!important}
.mermaid-diagram .edgeLabel .labelBkg{fill:var(--diagram-label-bg)!important;opacity:.96}
.mermaid-diagram .cluster rect{fill:var(--diagram-cluster)!important;stroke:var(--diagram-cluster-border)!important;stroke-width:1.2px!important;stroke-dasharray:5 4;rx:12px;ry:12px}
.mermaid-diagram .cluster-label text,.mermaid-diagram .cluster-label span{color:var(--muted)!important;fill:var(--muted)!important;font-weight:500}
.mermaid-diagram[data-diagram-type="sequenceDiagram"] .actor{rx:8px;ry:8px}
.mermaid-diagram svg text,.mermaid-diagram svg foreignObject{font-weight:400}
.module-card[hidden]{display:none}
.filters button:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));background:var(--brand-soft)}
.module-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:22px;flex-wrap:wrap;margin:26px 0 8px}
.module-hero h1{margin:0;font-size:clamp(28px,4vw,42px);line-height:1.18}
.module-sub{margin-top:8px;color:var(--muted);font-size:15px}
.module-about{max-width:780px;margin:12px 0 0;color:var(--muted);font-size:14px;line-height:1.8}
.connection{display:inline-flex;align-items:center;gap:7px;margin-top:12px;color:var(--muted);font-size:13px}
.connection::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--warning)}
.connection.online::before{background:var(--success)}
.module-stats{display:grid;grid-template-columns:repeat(3,minmax(110px,1fr));gap:9px}
.module-stats .stat{min-width:0;padding:10px 13px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);box-shadow:0 5px 18px rgba(31,42,68,.035)}
.module-stats .stat span{color:var(--muted);font-size:12px}
.module-stats .stat strong{display:block;margin-top:1px;font-size:23px;line-height:1.25;font-variant-numeric:tabular-nums}
.module-progress{margin:0 0 20px}
.module-progress .progress-head{display:flex;justify-content:space-between;gap:12px;margin-bottom:7px;color:var(--muted);font-size:13px}
.module-progress .progress-head strong{color:var(--text)}
.module-progress .bar{height:9px;overflow:hidden;border-radius:999px;background:var(--line)}
.module-progress .bar>div{width:0;height:100%;background:linear-gradient(90deg,var(--brand),var(--success));transition:width .22s ease}
.module-controls{display:grid;grid-template-columns:minmax(200px,2fr) repeat(2,minmax(140px,1fr));gap:12px;margin:0 0 18px;padding:14px;border:1px solid var(--line);border-radius:var(--radius-4);background:var(--panel);box-shadow:var(--shadow)}
.module-controls .field{display:grid;gap:6px;min-width:0}
.field[hidden]{display:none}
.module-controls .field label{color:var(--muted);font-size:13px;font-weight:650}
.module-controls input,.module-controls select{width:100%;min-width:0;padding:9px 10px;border:1px solid var(--line);border-radius:var(--radius-2);color:var(--text);background:var(--soft)}
.chapter-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(270px,100%),1fr));gap:13px}
.chapter-card{min-width:0;padding:15px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);box-shadow:0 7px 22px rgba(31,42,68,.04);transition:border-color .18s,transform .18s,box-shadow .18s}
.chapter-card:hover{border-color:color-mix(in srgb,var(--brand) 38%,var(--line));transform:translateY(-1px);box-shadow:0 11px 27px rgba(31,42,68,.075)}
.chapter-card.studied{box-shadow:inset 4px 0 var(--success),0 7px 22px rgba(31,42,68,.04)}
.chapter-card .card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.chapter-card h2{min-width:0;margin:0;font-size:16px;line-height:1.45}
.chapter-card h2 a{color:var(--text)}
.chapter-card h2 a:hover{color:var(--brand)}
.chapter-card .round-count{flex:0 0 auto;padding:2px 7px;border-radius:999px;color:var(--success);background:var(--success-soft);font-size:12px;font-variant-numeric:tabular-nums}
.chapter-card .meta{display:flex;gap:7px;flex-wrap:wrap;margin:8px 0;color:var(--muted);font-size:13px}
.chapter-card .pill{padding:2px 8px;border-radius:999px;color:var(--brand);background:var(--brand-soft)}
.chapter-card .difficulty-简单{color:var(--success)}
.chapter-card .difficulty-中等{color:var(--warning)}
.chapter-card .difficulty-困难{color:var(--danger)}
.chapter-card .method{min-height:46px;color:var(--muted);overflow-wrap:anywhere}
.chapter-card .card-actions{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:12px;padding-top:11px;border-top:1px solid var(--line)}
.chapter-card .last-study{min-width:0;color:var(--muted);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chapter-card .round-button{flex:0 0 auto;padding:6px 9px;border:1px solid color-mix(in srgb,var(--brand) 34%,var(--line));border-radius:var(--radius-1);color:var(--brand);background:var(--brand-soft);cursor:pointer}
.chapter-card .round-button:hover:not(:disabled){border-color:var(--brand);color:var(--brand-strong)}
.chapter-card .round-button:disabled{cursor:not-allowed;opacity:.52}
@media(max-width:760px){.module-hero{align-items:flex-start}.module-stats{width:100%;grid-template-columns:repeat(3,1fr)}.module-controls{grid-template-columns:1fr;padding:12px}.chapter-card .method{min-height:0}}
@media(max-width:520px){.module-stats{grid-template-columns:repeat(2,1fr)}.chapter-card .card-actions{align-items:flex-end}.chapter-card .last-study{white-space:normal}}

/* 章节阅读页：学习记录状态条（替代原固定侧栏，阅读区恢复全宽） */
/* Book table of contents. Keep chapter links dense enough to scan long books. */
.shell:has(>.module-hero){max-width:1100px}
.module-hero{align-items:center;flex-wrap:nowrap;margin:22px 0 18px;padding:clamp(16px,3vw,30px);border:1px solid var(--line);border-inline-start:4px solid var(--brand);border-radius:var(--radius-3);background:var(--panel)}
.module-hero>div:first-child{min-width:0}
.module-hero h1{font-size:clamp(24px,3.2vw,36px);overflow-wrap:anywhere}
.module-hero .module-about{margin-top:8px;line-height:1.65}
.module-hero .module-stats{flex:none;grid-template-columns:repeat(3,minmax(58px,1fr));gap:0}
.module-hero .stat{padding:4px 12px;border:0;border-inline-start:1px solid var(--line);border-radius:0;box-shadow:none;background:transparent}
.shell>.module-progress{height:auto;margin:0 0 14px;background:transparent;border-radius:0}
.shell>.module-progress .progress-head span{height:auto;background:none}
.shell>#chapterGrid.chapter-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px;padding:0 18px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel)}
#chapterGrid:empty{display:none}
#chapterGrid .chapter-card{align-content:center;padding:13px 2px;border:0;border-bottom:1px solid var(--line);border-radius:0;box-shadow:none;transform:none;background:transparent}
#chapterGrid .chapter-card h2 a{display:inline-block;overflow-wrap:anywhere;padding-block:5px}
#chapterGrid .chapter-card .card-actions{margin-top:5px;padding-top:0;border:0;flex-wrap:wrap}
#chapterGrid .chapter-card .meta{margin:3px 0}
#chapterGrid .guest-read-note,body:not(.is-authenticated) #chapterGrid .card-actions{display:none}
#chapterGrid .chapter-card.studied .round-count{font-weight:700}
body.is-guest .module-hero .module-stats{grid-template-columns:1fr}
.shelf-resume{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 12px;padding:16px 20px;border:1px solid var(--line);border-inline-start:4px solid var(--brand);border-radius:var(--radius-3);background:var(--panel);overflow-wrap:anywhere}
.shelf-resume[hidden]{display:none}
.shelf-resume h2{margin:0 0 4px;font-size:16px}
.shelf-resume [data-resume-book]{color:var(--brand)}
.resume-open{flex:none;padding:8px 14px;border-radius:var(--radius-2);background:var(--brand);color:white;font-weight:650}
@media(max-width:760px){
 .module-hero{display:block;margin:14px 0;padding:16px}
 .module-hero .module-stats{width:max-content;margin-top:10px}
 .module-hero .stat{display:flex;align-items:baseline;gap:4px;padding:0 9px}
 .module-hero .stat:first-child{padding-inline-start:0;border:0}
 .module-hero .stat strong{font-size:15px}
 body.is-guest .module-hero .module-stats{display:none}
 .module-controls{gap:8px}
 .shell>#chapterGrid.chapter-grid{grid-template-columns:minmax(0,1fr);padding:0 13px}
 #chapterGrid .chapter-card:last-child{border-bottom:0}
 .shelf-resume{align-items:flex-start;flex-wrap:wrap;padding:13px}
}

.chapter-status{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;margin:0 0 24px;padding:10px 14px;border:1px solid var(--line);border-radius:var(--radius-2);background:var(--soft);color:var(--muted);font-size:13px}
.chapter-status .auto-read-hint{font-size:12px;color:var(--muted);padding:2px 8px;border-radius:999px;background:color-mix(in srgb,var(--brand) 7%,transparent);border:1px dashed color-mix(in srgb,var(--brand) 24%,var(--line))}.chapter-status .complete-button{width:auto;margin-left:auto;padding:5px 12px;border:1px solid color-mix(in srgb,var(--brand) 34%,var(--line));border-radius:999px;color:var(--brand);background:var(--brand-soft);font-size:12px;cursor:pointer}
.chapter-status .complete-button:disabled{cursor:not-allowed;opacity:.5}
.chapter-status .notice,.chapter-status .toast{margin:0}

/* ===== 章节底部「完成本章」按钮 ===== */

/* 上次浏览位置提示条 */
.reading-pos-hint{position:fixed;left:50%;bottom:26px;transform:translate(-50%,14px);
display:flex;align-items:center;gap:12px;padding:9px 10px 9px 16px;border-radius:999px;
border:1px solid color-mix(in srgb,var(--brand) 30%,var(--line));background:var(--panel);
box-shadow:0 10px 30px rgba(31,42,68,.16);font-size:13px;color:var(--muted);
opacity:0;pointer-events:none;transition:opacity .24s ease,transform .24s ease;z-index:70}
.reading-pos-hint.show{opacity:1;transform:translate(-50%,0);pointer-events:auto}
.reading-pos-hint button{padding:5px 12px;border:1px solid color-mix(in srgb,var(--brand) 35%,var(--line));
border-radius:999px;background:var(--brand-soft);color:var(--brand);font:inherit;font-size:12.5px;
font-weight:650;cursor:pointer}
.reading-pos-hint button:hover{border-color:var(--brand)}
@media(max-width:640px){.reading-pos-hint{left:12px;right:12px;transform:translate(0,14px);justify-content:space-between}
.reading-pos-hint.show{transform:translate(0,0)}}
.chapter-complete-bottom{display:flex;flex-direction:column;align-items:center;gap:8px;
margin:44px 0 8px;padding:22px 16px;border-top:1px solid var(--line)}
.complete-bottom-btn{padding:11px 30px;border:1px solid color-mix(in srgb,var(--brand) 40%,var(--line));
border-radius:999px;background:var(--brand-soft);color:var(--brand);font:inherit;font-size:14.5px;
font-weight:700;cursor:pointer;transition:background-color .16s ease,border-color .16s ease,
box-shadow .2s ease,transform .14s ease}
.complete-bottom-btn:hover{background:color-mix(in srgb,var(--brand) 16%,var(--panel));
border-color:var(--brand);box-shadow:0 8px 22px color-mix(in srgb,var(--brand) 20%,transparent);
transform:translateY(-1px)}
.complete-bottom-btn:active{transform:translateY(0)}
.complete-bottom-btn:disabled{opacity:.55;cursor:not-allowed;transform:none;box-shadow:none}
.complete-bottom-btn.done{background:color-mix(in srgb,var(--success) 14%,var(--panel));
border-color:color-mix(in srgb,var(--success) 45%,var(--line));color:var(--success)}
.complete-bottom-hint{color:var(--muted);font-size:12px;text-align:center}
@media(max-width:640px){.complete-bottom-btn{width:100%;padding:12px 18px}}
.reader-body h2,.reader-body h3{scroll-margin-top:72px}

/* 阅读排版宽松化：加大行距、段距与留白，页面够宽不必挤 */
.reader{line-height:1.9;padding:clamp(30px,6vw,64px)}
.reader p{margin:17px 0}
.reader h2{margin:56px 0 18px}
.reader h3{margin:40px 0 14px}
.reader h4{margin:30px 0 11px}
.reader h5{margin:24px 0 9px;font-size:17px;line-height:1.55}
.reader h6{margin:20px 0 8px;font-size:16px;line-height:1.55}
.reader ul,.reader ol{padding-left:1.7em}
.reader li{margin:7px 0}
.reader blockquote{margin:26px 0;padding:15px 19px}
.reader code{padding:.16em .44em}
.reader pre{padding:21px 24px}
.reader th,.reader td{padding:13px 17px}
.reader table{margin:28px auto}
.reader img,.reader video{margin:30px auto}
.math-display-wrap{padding:16px;margin:26px 0}
.reader h1{margin:0 0 18px}
.chapter-status{margin:0 0 30px}
.review-rating-picker{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.review-rating-picker span{color:var(--muted);font-size:12px}.review-rating-picker button{padding:6px 10px;border:1px solid var(--line);border-radius:9px;color:var(--text);background:var(--panel);cursor:pointer;font:inherit;font-size:13px}.review-rating-picker button:hover{border-color:var(--brand);color:var(--brand)}
.chapter-nav{margin-top:44px;padding-top:26px}
.demo-embed{margin:26px 0;border:1px solid color-mix(in srgb,var(--brand) 22%,var(--line));border-radius:var(--radius-3);overflow:hidden;background:var(--panel);box-shadow:0 9px 28px rgba(31,42,68,.05)}
.demo-embed iframe{display:block;width:100%;height:560px;min-height:420px;border:0}

/* 书架待复习：总页汇总条 / 模块角标 / 模块页到期区块 / 章节卡徽标 */
.shelf-due-summary{margin:0 0 20px;padding:12px 16px;border:1px solid color-mix(in srgb,var(--brand) 26%,var(--line));border-radius:12px;background:linear-gradient(90deg,color-mix(in srgb,var(--brand) 8%,var(--panel)),var(--panel));display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.shelf-due-summary strong{color:var(--brand);font-variant-numeric:tabular-nums}
.shelf-due-summary .shelf-due-go{flex:0 0 auto;padding:6px 12px;border:1px solid color-mix(in srgb,var(--brand) 36%,var(--line));border-radius:999px;color:var(--brand);background:var(--brand-soft);font-size:13px;font-weight:650}
.shelf-due-summary .shelf-due-go:hover{text-decoration:none;border-color:var(--brand)}
.module-due-badge{flex:0 0 auto;margin-left:auto;padding:2px 8px;border-radius:999px;color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,var(--panel));font-size:12px;font-variant-numeric:tabular-nums}
.module-due-badge.overdue{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.module-card .card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:8px}
.module-card .card-head h2{min-width:0}
.module-due-badge[hidden]{display:none}
.module-due{margin:0 0 22px;padding:16px;border:1px solid var(--line);border-radius:var(--radius-4);background:var(--panel);box-shadow:var(--shadow)}
.module-due h2{margin:0 0 10px;font-size:18px}
.due-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap}
.due-head h2{margin:0}
.due-summary{color:var(--muted);font-size:13px;margin:0 0 10px}
.due-summary strong{color:var(--warning)}
.due-list{display:grid;gap:8px}.due-list.is-scrollable{max-height:164px;overflow-y:auto;padding-right:6px;scrollbar-width:thin;overscroll-behavior:contain}.due-list.is-scrollable::-webkit-scrollbar{width:6px}.due-list.is-scrollable::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--muted) 40%,transparent);border-radius:999px}
.due-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 12px;border:1px solid var(--line);border-radius:var(--radius-2);background:var(--soft)}
.due-item a{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text);font-weight:650}
.due-item a:hover{color:var(--brand)}
.due-item .due-date{flex:0 0 auto;padding:2px 8px;border-radius:999px;font-size:12px;color:var(--success);background:var(--success-soft);font-variant-numeric:tabular-nums}
.due-item.due-overdue .due-date{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.due-empty{padding:10px 4px;color:var(--muted);font-size:13px}
.chapter-card .due-pill{flex:0 0 auto;padding:2px 7px;border-radius:999px;font-size:12px;color:var(--warning);background:color-mix(in srgb,var(--warning) 14%,var(--panel))}
.chapter-card .due-pill.overdue{color:var(--danger);background:color-mix(in srgb,var(--danger) 12%,var(--panel))}
.chapter-status .due-line{font-variant-numeric:tabular-nums}
.chapter-status .due-line.due-overdue{color:var(--danger);font-weight:650}

/* 游客可读模式：仅隐藏个人统计和写作控件，公开正文、目录与搜索保持可用 */
body.auth-checking .auth-private,body.is-guest .auth-private,body.auth-error .auth-private{display:none!important}
.guest-mode{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;margin:0 0 20px;padding:16px 18px;border:1px solid color-mix(in srgb,var(--brand) 28%,var(--line));border-radius:var(--radius-3);background:linear-gradient(135deg,var(--brand-soft),var(--panel));box-shadow:var(--shadow)}
.guest-mode[hidden]{display:none}.guest-mode strong{display:block;font-size:16px}.guest-mode p{margin:3px 0 0;color:var(--muted);font-size:13px}.guest-mode-actions{display:flex;gap:8px;flex-wrap:wrap}.guest-mode-actions a{padding:7px 12px;border:1px solid var(--line);border-radius:9px;color:var(--text);background:var(--panel);font-size:13px;font-weight:650}.guest-mode-actions .primary{border-color:var(--brand);color:#fff;background:var(--brand)}.guest-read-note{display:inline-flex;padding:2px 8px;border-radius:999px;color:var(--muted);background:var(--soft);font-size:12px;white-space:nowrap}
.chapter-status .guest-mode{margin:10px 0 0;padding:12px 14px;box-shadow:none}

/* 代码高亮：固定深色主题（与 Hot100 题解页一致），不随明暗主题切换，任意主题下都清晰 */
:root{--code-bg:#151a24;--code-text:#e9edf7}
.reader pre{color:var(--code-text);background:var(--code-bg)}
.reader .codehilite .k,.reader .codehilite .kd,.reader .codehilite .kn,.reader .codehilite .kt{color:#c792ea}
.reader .codehilite .s,.reader .codehilite .s1,.reader .codehilite .s2,.reader .codehilite .sb,.reader .codehilite .sc,.reader .codehilite .dl{color:#c3e88d}
.reader .codehilite .c,.reader .codehilite .c1,.reader .codehilite .cm,.reader .codehilite .cs{color:#8b98b2;font-style:italic}
.reader .codehilite .n,.reader .codehilite .p,.reader .codehilite .w{color:#e9edf7}
.reader .codehilite .na{color:#82aaff}
.reader .codehilite .nf,.reader .codehilite .nn,.reader .codehilite .nc,.reader .codehilite .nb,.reader .codehilite .bp{color:#82aaff}
.reader .codehilite .mi,.reader .codehilite .mf,.reader .codehilite .il,.reader .codehilite .m{color:#f78c6c}
.reader .codehilite .o,.reader .codehilite .ow{color:#89ddff}
.reader .codehilite .nv,.reader .codehilite .vc,.reader .codehilite .vg,.reader .codehilite .vi,.reader .codehilite .nl{color:#ffcb6b}
.reader .codehilite .err{color:#ff7b72}


/* ===== 移动端改进补丁（MOBILE-UX-REPORT Task 1-5） ===== */
/* 兜底：任何漏网内容不再撑破整页（clip 不产生滚动条、不裁切粘贴选区） */
body{overflow-x:clip}
/* 行内代码 / 链接 / 标题可断行 */
a{overflow-wrap:anywhere}
.reader code{overflow-wrap:anywhere;word-break:break-word}
.reader h1,.reader h2,.reader h3,.reader h4,.reader h5,.reader h6{overflow-wrap:break-word}
.reader blockquote p{overflow-wrap:anywhere}
/* pre 块内的 code 不受影响（保持代码原样，由 pre 自身横向滚动控制） */
.reader pre code{overflow-wrap:normal;word-break:normal}

/* 移动端阅读适配：内容区放宽、字号收缩、代码块软换行、表格紧凑 */
@media(max-width:640px){
  html{-webkit-text-size-adjust:100%}
  .shell{width:calc(100% - 20px)}
  .reader{padding:22px 14px 34px}
  .reader h1{font-size:27px}
  .reader h2{font-size:21px;margin:40px 0 14px}
  .reader h3{font-size:18px}
  .reader h5{font-size:16px}
  .reader h6{font-size:16px}
  .reader pre{font-size:12.5px;padding:16px 14px}
  .reader pre:not(.mermaid){white-space:pre;word-break:normal;overflow-x:auto}
  .reader th,.reader td{padding:8px 9px}
  .reader table{font-size:13px;margin:18px auto}
  .chapter-status{font-size:12px;padding:8px 10px;gap:8px 10px}
  .chapter-status .complete-button{min-height:40px;padding:6px 14px}.chapter-status .fav-chapter[aria-pressed="true"]{border-color:var(--brand);color:var(--brand);background:color-mix(in srgb,var(--brand) 10%,var(--panel));font-weight:650}
  .chapter-nav a{padding:9px 14px}
  .math-display-wrap{padding:10px;font-size:.95em}
  .demo-embed iframe{height:420px;min-height:320px}
}
/* 触屏设备给可横滚容器加提示（桌面 hover 设备不显示） */
@media(hover:none){
  .mermaid-diagram::after{display:none}
}

/* ===== 书籍插图（matplotlib 生成图表）===== */
.book-figure{margin:24px auto;max-width:860px;text-align:center}
.book-figure img{width:100%;height:auto;border:1px solid var(--line);border-radius:12px;background:#fff;box-shadow:0 8px 24px rgba(31,42,68,.07);padding:8px}
.book-figure figcaption{margin-top:8px;font-size:12.5px;color:var(--muted)}
@media(prefers-color-scheme:dark){.book-figure img{background:#f7f9ff}}

/* ===== Mindmap 知识体系总览美化（总分结构） ===== */
.mermaid-diagram[data-diagram-type="mindmap"]{background:linear-gradient(180deg,#f7f9ff 0%,#ffffff 62%);border-color:#e3e9f4;padding:4px}
.mermaid-diagram[data-diagram-type="mindmap"] pre.mermaid{padding:14px}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node path,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node circle,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node rect{stroke-width:1.4px!important;transition:filter .15s ease}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node:hover path,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node:hover circle{filter:brightness(1.03)}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node text{font-weight:600!important;font-size:13.5px!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root circle,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root path{fill:#5654d4!important;stroke:#413fb5!important;filter:drop-shadow(0 10px 20px rgba(86,84,212,.35))}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root text{fill:#ffffff!important;color:#ffffff!important;font-size:15px!important;font-weight:750!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 path{fill:#eaf2ff!important;stroke:#8fb4e8!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 text{fill:#1f3a66!important;color:#1f3a66!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 path{fill:#e7f7ef!important;stroke:#7fc9a4!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 text{fill:#14532d!important;color:#14532d!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 path{fill:#fff4e2!important;stroke:#e3b676!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 text{fill:#7a4a12!important;color:#7a4a12!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 path{fill:#f1ecff!important;stroke:#b49ae6!important}
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 .nodeLabel,
.mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 text{fill:#4c2a7a!important;color:#4c2a7a!important}
.mermaid-diagram[data-diagram-type="mindmap"] path.edge{stroke-width:2px!important;opacity:.85}
.mermaid-diagram[data-diagram-type="mindmap"] .section-edge-0{stroke:#a8c2ea!important}
.mermaid-diagram[data-diagram-type="mindmap"] .section-edge-1{stroke:#9ad3b6!important}
.mermaid-diagram[data-diagram-type="mindmap"] .section-edge-2{stroke:#e8c48c!important}
.mermaid-diagram[data-diagram-type="mindmap"] .section-edge-3{stroke:#c3abe9!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"]{background:linear-gradient(180deg,#1b2230 0%,#151b26 70%);border-color:#2a3446}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root circle,
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-root path{fill:#7f7dff!important;stroke:#a9a7ff!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 path{fill:#1e2a44!important;stroke:#4f6f9e!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 .nodeLabel,
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-0 text{fill:#cfe0ff!important;color:#cfe0ff!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 path{fill:#17352a!important;stroke:#3f8763!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 .nodeLabel,
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-1 text{fill:#c9f0dc!important;color:#c9f0dc!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 path{fill:#3a2c15!important;stroke:#8f6a33!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 .nodeLabel,
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-2 text{fill:#ffe3b8!important;color:#ffe3b8!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 path{fill:#2a2140!important;stroke:#6d54a3!important}
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 .nodeLabel,
html[data-theme="dark"] .mermaid-diagram[data-diagram-type="mindmap"] .mindmap-node.section-3 text{fill:#e2d4ff!important;color:#e2d4ff!important}

/* ===== 手动主题切换（theme-toggle.js 设置 data-theme） ===== */
html[data-theme="dark"]{color-scheme:dark;--bg:#0f131b;--panel:#181e29;--soft:#141a24;--text:#edf2fb;--muted:#a7b2c4;--line:rgba(148,163,190,.22);--brand:#b2b0ff;--brand-soft:#292955;--success:#79d8a8;--success-soft:#17382b;--warning:#ffc474;--shadow:0 18px 46px rgba(0,0,0,.22);--diagram-surface:#1b2230;--diagram-glow:#262c4a;--diagram-node:#263042;--diagram-node-border:#8b88f0;--diagram-decision:#3a2f1e;--diagram-decision-border:#dfa34c;--diagram-cluster:#1f2735;--diagram-cluster-border:#3d4a5e;--diagram-line:#5d6b80;--diagram-label-bg:#1b2230;--diagram-node-text:#dce4f2}
html[data-theme="light"]{color-scheme:light;--bg:#f3f5fa;--panel:#fff;--soft:#f7f8fc;--text:#172033;--muted:#647188;--line:#dce2ec;--brand:#5654d4;--brand-soft:#eeedff;--success:#13764b;--success-soft:#e7f6ee;--warning:#a45a00;--shadow:0 14px 38px rgba(31,42,68,.075);--diagram-surface:#fbfcff;--diagram-node:#f1f2ff;--diagram-node-border:#7775dc;--diagram-decision:#fff7e8;--diagram-decision-border:#dfa34c;--diagram-cluster:#f7f9fd;--diagram-cluster-border:#d4dbe7;--diagram-line:#8490a3;--diagram-label-bg:#fbfcff;--diagram-node-text:#344056;--diagram-glow:#f1f2ff}

/* ===== On This Page 粘性目录 + 复制按钮（P0） ===== */
.reader-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:22px;align-items:start}
.reader-grid.has-otp{grid-template-columns:minmax(0,1fr) 224px}
.otp{position:sticky;top:14px;max-height:calc(100vh - 32px);overflow:auto;padding:14px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);box-shadow:var(--shadow)}
.otp-title{margin:0 0 8px;color:var(--muted);font-size:12px;font-weight:700;letter-spacing:.04em}
.otp ul{list-style:none;margin:0;padding:0}
.otp li{margin:2px 0}
.otp a{display:block;padding:4px 8px;border-radius:var(--radius-1);color:var(--muted);font-size:13px;overflow-wrap:anywhere}
.otp a:hover{color:var(--text);background:var(--soft);text-decoration:none}
.otp a.active{color:var(--brand);background:var(--brand-soft);font-weight:650}
.otp li.lv3 a{padding-left:20px;font-size:12px}
.reader pre{position:relative}
.copy-btn{position:absolute;top:9px;right:9px;padding:3px 11px;border:1px solid color-mix(in srgb,var(--code-text) 25%,transparent);border-radius:var(--radius-1);color:var(--code-text);background:color-mix(in srgb,var(--code-text) 8%,transparent);font-size:12px;cursor:pointer;opacity:.72}
.copy-btn:hover{opacity:1;background:color-mix(in srgb,var(--code-text) 16%,transparent)}
@media(max-width:1150px){.reader-grid.has-otp{grid-template-columns:1fr}.otp{order:-1;position:static;max-height:none}}
/* ===== P1 微动效 + 提示框 + 表格遮罩（克制原则：只做响应式与单点提示） ===== */
.read-progress{position:fixed;top:0;left:0;height:2px;width:0;z-index:9990;
background:linear-gradient(90deg,var(--brand),var(--success));transition:width .1s linear}
@media(prefers-reduced-motion:no-preference){
.markdown-body a:not(.no-underline){text-decoration:none;
background-image:linear-gradient(var(--brand),var(--brand));
background-size:0% 1.5px;background-repeat:no-repeat;
background-position:0 100%;transition:background-size .25s var(--ease-out)}
.markdown-body a:not(.no-underline):hover{background-size:100% 1.5px}}
.module-card,.chapter-card{transition:box-shadow .2s var(--ease-out),transform .2s var(--ease-out)}
.module-card:hover,.chapter-card:hover{transform:translateY(-1px);
box-shadow:0 10px 28px color-mix(in srgb,var(--brand) 12%,transparent)}
.aside{margin:18px 0;padding:12px 16px;border-radius:var(--radius-2);border:1px solid;
border-left-width:4px;font-size:.95em}
.aside .aside-title{font-weight:700;margin-bottom:4px;display:block}
.aside-note{border-color:color-mix(in srgb,var(--brand) 35%,var(--line));
background:color-mix(in srgb,var(--brand) 7%,var(--panel))}
.aside-note .aside-title{color:var(--brand)}
.aside-warn{border-color:color-mix(in srgb,var(--warning) 45%,var(--line));
background:color-mix(in srgb,var(--warning) 8%,var(--panel))}
.aside-warn .aside-title{color:var(--warning)}
.aside-ok{border-color:color-mix(in srgb,var(--success) 40%,var(--line));
background:color-mix(in srgb,var(--success) 7%,var(--panel))}
.aside-ok .aside-title{color:var(--success)}
.aside-err{border-color:color-mix(in srgb,#c1363e 40%,var(--line));
background:color-mix(in srgb,#c1363e 7%,var(--panel))}
.aside-err .aside-title{color:#c1363e}
.table-wrap,.reader table{position:relative}
.table-scroll-hint{position:relative}
.table-scroll-hint::after{content:"";position:absolute;top:0;right:0;bottom:0;width:28px;
pointer-events:none;background:linear-gradient(to left,var(--bg,rgba(0,0,0,.04)),transparent);
opacity:0;transition:opacity .2s}
.table-scroll-hint.has-overflow::after{opacity:1}

/* ===== 表格统一样式（横线为主 + hover 高亮，后写覆盖旧的 per-cell 边框） ===== */
.reader table,.chapter-list table{width:100%;max-width:100%;border-collapse:separate;border-spacing:0;
font-size:.93em;border:1px solid var(--line);border-radius:var(--radius-2);overflow:hidden}
.reader th,.chapter-list th{background:var(--soft);font-weight:700;color:var(--text)}
.reader th,.reader td,.chapter-list th,.chapter-list td{padding:9px 13px;border:0;
border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.reader tbody tr:last-child td,.chapter-list tbody tr:last-child td{border-bottom:0}
.reader tbody tr{transition:background .12s ease}
.reader tbody tr:nth-child(even) td{background:color-mix(in srgb,var(--soft) 55%,transparent)}
.reader tbody tr:hover td{background:color-mix(in srgb,var(--brand) 8%,var(--panel))}
.reader table{display:table;width:100%;max-width:100%;margin:20px 0;overflow:hidden}

.module-card:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));box-shadow:0 10px 28px color-mix(in srgb,var(--brand) 14%,transparent),0 0 0 1px color-mix(in srgb,var(--brand) 18%,transparent)}
.search-snippet{margin:8px 0 0;color:var(--muted);font-size:13px;line-height:1.55}.search-snippet mark{padding:0 2px;border-radius:3px;color:var(--text);background:color-mix(in srgb,var(--warning) 28%,var(--panel))}
.topbar a[aria-current="page"]{color:var(--brand);background:var(--brand-soft);font-weight:700}
::selection{background:color-mix(in srgb,var(--brand) 24%,transparent)}
/* ===== 书架阅读：复用 Hot100 题解页的三栏骨架 ===== */
.chapter-shell.site-shell-cols{display:grid;grid-template-columns:216px minmax(0,1fr) 232px;gap:20px;align-items:start;width:calc(100% - 400px);margin:0 auto;padding:20px 0 56px}
.chapter-shell.site-shell-cols>.topbar{grid-column:1/-1;margin-bottom:0}
.chapter-shell.site-shell-cols>.reader{grid-column:2;width:100%;max-width:none;min-width:0;padding:clamp(32px,4vw,56px)}
.chapter-shell .shelf-topic-rail,.chapter-shell .sol-rail-right{position:sticky;top:14px;min-width:0;max-height:calc(100vh - 32px);overflow:auto;padding:14px 12px;border:1px solid var(--line);border-radius:var(--radius-3);background:var(--panel);box-shadow:var(--shadow)}
.chapter-shell .shelf-topic-rail{grid-column:1;overflow:hidden;view-transition-name:topic-rail}@view-transition{navigation:auto}@media (prefers-reduced-motion: reduce){@view-transition{navigation:none}}
.chapter-shell .sol-rail-right{grid-column:3}
.chapter-shell .sol-rail-title{margin:0 0 9px;color:var(--muted);font-size:12px;font-weight:700;letter-spacing:.04em}
.shelf-topic-rail summary{display:flex;align-items:center;justify-content:space-between;gap:8px;cursor:pointer;color:var(--muted);font-size:12px;font-weight:700;list-style:none}
.shelf-topic-rail summary::-webkit-details-marker{display:none}
.shelf-topic-count{flex:none;color:var(--muted);font-size:11px;font-weight:500}
.shelf-topic-links{max-height:calc(100vh - 83px);margin-top:9px;overflow:auto}
.shelf-topic-link{display:flex;align-items:flex-start;gap:8px;padding:5px 7px;border-radius:7px;color:var(--muted);font-size:12px;line-height:1.5}
.shelf-topic-link:hover{color:var(--text);background:var(--soft);text-decoration:none}
.shelf-topic-link.current{color:var(--brand);background:var(--brand-soft);font-weight:700}
.shelf-topic-number{flex:none;font-variant-numeric:tabular-nums;opacity:.8}
.shelf-topic-label{min-width:0;overflow-wrap:anywhere}
.chapter-shell .reader-grid{display:block;width:100%;max-width:none;margin:0}
.chapter-shell .reader-body{width:100%;min-width:0;max-width:none}
.chapter-shell .sol-rail-right .toc ul{list-style:none;margin:0;padding:0}
.chapter-shell .sol-rail-right .toc li{margin:3px 0}
.chapter-shell .sol-rail-right .toc a{display:block;padding:3px 8px;border-radius:6px;color:var(--muted);font-size:12.5px;overflow-wrap:anywhere}
.chapter-shell .sol-rail-right .toc a:hover{color:var(--text);background:var(--soft);text-decoration:none}
.chapter-shell .sol-rail-right .toc a.active{color:var(--brand);background:var(--brand-soft);font-weight:650}
.chapter-shell .sol-rail-right .toc li.lv3 a{padding-left:20px;font-size:12px}.chapter-shell .sol-rail-right .toc li.lv4 a{padding-left:34px;font-size:12px}
.chapter-shell .toc-empty{padding:4px 8px;color:var(--muted);font-size:12px}
.reader-body video{width:auto}.reader-body img,.reader-body video{max-width:min(100%,680px);max-height:min(72vh,720px);object-fit:contain}
@media(max-width:1440px){
 .chapter-shell.site-shell-cols{width:calc(100% - 100px);grid-template-columns:minmax(0,1fr) 232px}
 .chapter-shell>.shelf-topic-rail{display:none}
 .chapter-shell.site-shell-cols>.reader{grid-column:1}
 .chapter-shell .sol-rail-right{grid-column:2}
}
@media(max-width:1150px){
 .chapter-shell.site-shell-cols{width:calc(100% - 40px);grid-template-columns:minmax(0,1fr)}
 .chapter-shell>.shelf-topic-rail{display:block}
 .chapter-shell .sol-rail-right{display:none}
 .chapter-shell>.reader,.chapter-shell>.shelf-topic-rail{grid-column:1}
 .chapter-shell>.reader{padding:clamp(20px,3vw,36px)}
 .shelf-topic-rail{position:static;max-height:none}
 .shelf-topic-links{max-height:min(280px,40vh)}
}
@media(max-width:640px){
 .chapter-shell.site-shell-cols{width:calc(100% - 20px);gap:12px}
 .chapter-shell>.reader{padding:20px 14px 30px}
 .shelf-topic-rail{padding:10px 12px}
 .reader-body img,.reader-body video{max-width:min(100%,560px);max-height:65vh}
}
/* Mermaid 图表采用紧凑留白；桌面按容器缩放，窄屏保留可读尺寸并允许横向浏览。 */
.mermaid-diagram{margin-block:18px}
.reader pre.mermaid{min-height:0;padding:16px}
@media(max-width:860px){.reader pre.mermaid{padding:14px}}
@media(max-width:560px){.reader pre.mermaid{min-height:0;padding:10px}}
@media(hover:none){.mermaid-diagram::after{content:"流程图已适配窄屏"}}
@media(max-width:640px){.reader pre.mermaid{justify-content:flex-start}.reader pre.mermaid svg{flex:none;width:auto!important;max-width:100%!important}}
@view-transition{navigation:auto}
html,body,.module-card,.chapter-list,.reader,.chapter-side{transition:background-color .25s ease,border-color .25s ease,color .25s ease}
.topbar a[aria-current="page"]{color:var(--brand);background:var(--brand-soft);font-weight:700}

"""


# Shared responsive layout is embedded so existing generated pages and exports inherit it.
LIBRARY_CSS += "\n" + (HOT100_ROOT / "assets" / "workspace-layout.css").read_text(encoding="utf-8")
LIBRARY_CSS += r"""

/* Shelf and book landing pages only. Keep desktop chips as the fallback. */
#chipRow .phone-category, #chipRow .phone-reset, .shelf-tools .phone-hits {display:none}
@media screen and (max-width:600px) {
  body:has(#shelfSearch) .topbar,
  .shell:has(> #chapterGrid) > .topbar {
    display:flex;
    align-items:center;
    gap:4px;
    margin:0 0 10px;
    padding:0;
    border:0;
    border-bottom:1px solid var(--line);
    border-radius:0;
    background:transparent;
    box-shadow:none;
  }
  .shell:has(> #chapterGrid) > .topbar nav {
    flex:1 0 auto;
    justify-content:space-between;
    gap:2px;
    width:auto;
    padding:0;
  }
  .shell:has(> #chapterGrid) > .topbar a {
    display:inline-flex;
    min-height:44px;
    align-items:center;
    padding:0 2px;
    border:0;
    font-size:13px;
    white-space:nowrap;
  }
  .shell:has(> #chapterGrid) > .topbar .brand {color:var(--text);background:none}
  body:has(#shelfSearch) .hero {margin:0 0 10px}
  body:has(#shelfSearch) .hero h1 {font-size:22px}
  body:has(#shelfSearch) .track-row:not(:has(#projectNotesTrack:not([hidden]))) {
    grid-template-columns:1fr 1fr 1.45fr;
  }
  body:has(#shelfSearch) .track-row:has(#projectNotesTrack:not([hidden])) {
    grid-template-columns:repeat(2,minmax(0,1fr));
  }
  body:has(#shelfSearch) .track-card.active {transform:none;background:var(--brand-soft);box-shadow:inset 0 -3px var(--brand)}
  #chipRow:has(.phone-category) [data-cat-filter] {display:none}
  #chipRow .phone-category {
    display:block;
    flex:1;
    min-width:0;
    padding:0 8px;
    border:1px solid var(--line);
    border-radius:9px;
    background:var(--panel);
    color:var(--text);
    font-size:16px;
    min-height:44px;
  }
  #chipRow .phone-reset, .shelf-tools .phone-hits:not([hidden]), #shelfResult button {
    display:inline-flex;
    align-items:center;
    justify-content:center;
    min-height:44px;
    padding:0 10px;
    border:1px solid var(--line);
    border-radius:9px;
    color:var(--text);
    background:var(--panel);
    font-size:14px;
  }
  #shelfScopeLabel:not([hidden]) {display:flex;align-items:center;gap:6px;min-height:44px}
  #shelfScope {width:20px;height:20px;accent-color:var(--brand)}
  #shelfResult {font-size:13px;line-height:1.5;overflow-wrap:anywhere}
  #chapterHits .hit-item {min-height:44px;overflow-wrap:anywhere;scroll-margin-top:60px}
  body:has(#shelfSearch:not(:placeholder-shown)) :is(#shelfResume,#shelfDueSummary,#shelfBookHeading) {display:none}
  #shelfDueSummary {margin:0 0 8px;padding:6px 10px;gap:4px;font-size:13px;line-height:1.5}
  #shelfDueSummary .shelf-due-go {display:flex;align-items:center;min-height:44px}
  #shelfResume:not([hidden]) {display:grid;grid-template-columns:minmax(0,1fr) auto}
  #shelfResume h2 {font-size:14px;margin:0}
  #shelfResume [aria-hidden] {display:none}
  #shelfResume [data-resume-chapter] {display:block;color:var(--muted);font-size:13px}
  #shelfResume {padding:8px 10px;gap:6px;font-size:14px;line-height:1.5}
  #shelfResume a {display:inline-flex;align-items:center;min-height:44px}
  #shelfResume .resume-open {background:var(--brand-soft);color:var(--text)}
  body:has(#shelfSearch) .module-card {position:relative}
  body:has(#shelfSearch) .module-card .module-progress-row {margin:0 0 0 36px;font-size:12px}
  body:has(#shelfSearch) .module-card .module-progress {margin:0;height:5px}
  .module-card .module-progress-pct {order:1;text-align:end}
  #shelfSearch::placeholder, .module-controls input::placeholder {color:color-mix(in srgb,var(--text) 25%,var(--muted));opacity:1}
  body:has(#shelfSearch) .module-card .module-icon {margin:0}
  body:has(#shelfSearch) .module-card .module-meta {flex-wrap:wrap;overflow-wrap:anywhere}
  body:has(#shelfSearch) .module-card h2 a {color:var(--text)}
  body:has(#shelfSearch) .module-card h2 a::after {content:"";position:absolute;inset:0 50px 0 0}
  body:has(#shelfSearch) .module-card:active, #chapterGrid .chapter-card h2 a:active {background:var(--brand-soft)}

  .shell:has(> #chapterGrid) > .module-hero {
    margin:12px 0 6px;
    padding:0;
    border:0;
    box-shadow:none;
    background:none;
  }
  .module-hero h1 {margin:0;font-size:clamp(21px,5.8vw,26px);line-height:1.32;text-wrap:balance}
  .module-hero .module-sub, .module-hero .module-about {margin:5px 0 0;font-size:13px;line-height:1.55;overflow-wrap:anywhere}
  .module-hero .module-stats {display:none}
  body.is-authenticated .module-hero .module-stats {
    display:inline-flex;
    vertical-align:middle;
    margin:4px 0 0;
    width:auto;
    font-size:13px;
  }
  .module-hero .stat:not(:last-child) {display:none}
  .module-hero #connection.online {margin:4px 8px 0 0;vertical-align:middle}
  body.is-guest .module-hero #connection, body.is-guest .shell:has(> #chapterGrid) #guestModeCopy {display:none}
  body.is-guest .shell:has(> #chapterGrid) #guestMode:not([hidden]) {
    margin:0 0 6px;
    padding:0;
    gap:8px;
    border:0;
    background:none;
    box-shadow:none;
  }
  .shell:has(> #chapterGrid, > #moduleGrid) > :is(#shelfGuestMode,#guestMode) .guest-mode-actions a {display:inline-flex;align-items:center;min-height:44px}
  .shell:has(> #chapterGrid, > #moduleGrid) > :is(#shelfGuestMode,#guestMode) .guest-mode-actions .primary {background:var(--brand-soft);color:var(--text)}
  .shell:has(> #chapterGrid, > #moduleGrid) > :is(#shelfGuestMode,#guestMode) strong {font-size:14px;color:var(--muted)}
  .shell:has(> #chapterGrid) > :is(.module-progress,.module-due) {margin:8px 0;padding:10px;box-shadow:none}
  #moduleDue .due-item {padding:0 8px}
  #moduleDue .due-item a {flex:1;line-height:44px}
  .module-controls {
    grid-template-columns:repeat(2,minmax(0,1fr));
    margin:0 0 8px;
    padding:0;
    border:0;
    background:none;
    box-shadow:none;
  }
  .module-controls .field:first-child,
  .module-controls #topicWrap[hidden] + .field,
  body:not(.is-authenticated) .module-controls #topicWrap {grid-column:1/-1}
  .module-controls label {position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
  .module-controls :is(input,select) {min-height:46px;font-size:16px;background:var(--panel)}
  .shell > #chapterGrid.chapter-grid {padding:0 10px}
  #chapterGrid .chapter-card {padding:3px 0}
  #chapterGrid .chapter-card .card-head {align-items:center;gap:5px}
  #chapterGrid .chapter-card h2 {flex:1}
  #chapterGrid .chapter-card h2 a {
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:8px;
    min-height:48px;
    padding-block:8px;
    line-height:1.5;
  }
  #chapterGrid .chapter-card h2:only-child a::after {content:"›";color:var(--brand);font-size:20px;font-weight:500}
  #chapterGrid .chapter-card .meta {margin:0 0 6px;overflow-wrap:anywhere}
  #chapterGrid .chapter-card .card-actions {margin:0 0 6px;align-items:center}
  #chapterGrid .review-rating-picker {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%}
  #chapterGrid .review-rating-picker span {grid-column:1/-1}
  #chapterGrid .last-study {flex:1;overflow-wrap:anywhere}
  #chapterGrid :is(.round-button,.review-rating-picker button) {min-height:44px;min-width:44px}
}

/* Phone layout for generated shelf chapters. */
@media screen and (max-width: 640px) {
  .chapter-shell.site-shell-cols { gap: 8px; }
  .chapter-shell.site-shell-cols > .topbar { margin-bottom: 0; }
  .chapter-shell.site-shell-cols > .reader { padding: 16px clamp(12px, 3.6vw, 22px) 30px; box-shadow: none; }
  .chapter-shell > .topbar nav {
    min-width: 0;
    flex-wrap: nowrap;
    overflow-x: auto;
  }
  .chapter-shell > .topbar nav a {
    flex: none;
    display: flex;
    align-items: center;
    min-height: 44px;
  }
  .chapter-shell.site-shell-cols > .shelf-topic-rail {
    display: block;
    position: static;
    padding: 0 12px;
    box-shadow: none;
  }
  .chapter-shell .shelf-topic-rail summary { min-height: 44px; justify-content: flex-start; }
  .chapter-shell .shelf-topic-rail summary::before {
    content: "";
    width: 6px;
    height: 6px;
    border: solid currentColor;
    border-width: 0 1.5px 1.5px 0;
    transform: rotate(-45deg);
  }
  .chapter-shell .shelf-topic-rail[open] summary::before { transform: rotate(45deg); }
  .chapter-shell .shelf-topic-count { margin-inline-start: auto; }
  .chapter-shell .shelf-topic-links { margin: 0 0 8px; border-top: 1px solid var(--line); }
  .chapter-shell .shelf-topic-link { min-height: 44px; align-items: center; font-size: 13px; }

  .chapter-shell .reader > .breadcrumb { gap: 3px 6px; margin: 0 0 10px; font-size: 12px; }
  .chapter-shell .breadcrumb :is([aria-current="page"], [aria-hidden]:has(+ [aria-current="page"])) { display: none; }
  .chapter-shell .reader > .module-meta { display: block; margin-bottom: 6px; font-size: 12px; }
  .chapter-shell .reader > .module-meta .muted { display: inline-block; }
  .chapter-shell .reader h1 {
    margin-bottom: 14px;
    font-size: clamp(25px, 7vw, 32px);
    line-height: 1.22;
    text-wrap: balance;
    overflow-wrap: anywhere;
  }
  .chapter-shell .chapter-status { margin-bottom: 18px; gap: 6px 8px; }
  .chapter-shell .chapter-status .complete-button { margin-inline-start: 0; padding-inline: 10px; }
  .chapter-shell .chapter-status .auto-read-hint {
    flex-basis: 100%;
    padding: 0;
    border: 0;
    background: none;
  }
  .chapter-shell .reader-body { font-size: 16px; line-height: 1.74; overflow-wrap: anywhere; }
  .chapter-shell .reader-body h2 { margin: 32px 0 12px; font-size: 21px; }
  .chapter-shell .reader-body h3 { margin: 24px 0 8px; font-size: 18px; }
  .chapter-shell .reader-body h4 { margin: 20px 0 8px; }
  .chapter-shell .reader-body p { margin-block: 12px; }
  .chapter-shell .reader-body :is(ul, ol) { padding-inline-start: 1.4em; }
  .chapter-shell .reader-body blockquote { margin-block: 16px; padding: 10px 12px; }
  .chapter-shell .reader-body pre:not(.mermaid) {
    padding: 12px 10px;
    overflow-x: auto;
    white-space: pre;
    overflow-wrap: normal;
    word-break: normal;
    font-size: 13px;
    line-height: 1.55;
  }
  .chapter-shell .reader-body pre:has(> .copy-btn) { padding-top: 52px; }
  .chapter-shell .reader-body .copy-btn { inset: 4px 6px auto auto; min-height: 44px; }
  .chapter-shell .reader-body :is(th, td) { min-width: 6em; line-height: 1.55; }
  .chapter-shell .reader-body table { max-width: 100%; }
}
"""

# 章节页 Mermaid 图表的浏览器端渲染驱动，构建时写入 library/assets/library-mermaid.js。
# 原理：构建端不渲染 Mermaid，只把源码以 <pre class="mermaid"> 形式留在 HTML；
# 页面加载后本脚本调用全局 mermaid 逐图渲染(startOnLoad:false + 手动 run，
# 避免并发生成临时 ID 冲突)，单图语法失败只标记 .is-error，不阻断同页其余图。
MERMAID_JS = r"""
(async () => {
  const diagrams = [...document.querySelectorAll('.mermaid-diagram .mermaid')];
  if (!diagrams.length) return;
  const markFailed = (node) => {
    const figure = node.closest('.mermaid-diagram');
    if (figure) figure.classList.add('is-error');
  };
  if (!window.mermaid) {
    diagrams.forEach(markFailed);
    return;
  }
  // 缓存原始源码：mermaid 渲染会把节点内容替换成 svg+样式，切换主题重渲染前需还原
  diagrams.forEach((node) => { if (!node.dataset.origSrc) node.dataset.origSrc = node.textContent; });

  // 配色跟随站内主题：实时读取 library.css 的 --diagram-* 令牌（浅/深两套齐全），
  // 不再写死浅色调色板 —— 否则深色模式下节点/标签的黑色文字在深色底上不可见。
  const token = (name, fallback) => {
    const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return value || fallback;
  };
  const palette = () => ({
    background: token('--diagram-surface', '#fbfcff'),
    primaryColor: token('--diagram-node', '#f1f2ff'),
    primaryTextColor: token('--diagram-node-text', '#344056'),
    primaryBorderColor: token('--diagram-node-border', '#7775dc'),
    secondaryColor: token('--diagram-cluster', '#f7f9fd'),
    tertiaryColor: token('--diagram-label-bg', '#fbfcff'),
    lineColor: token('--diagram-line', '#8490a3'),
    textColor: token('--diagram-node-text', '#344056'),
    mainBkg: token('--diagram-node', '#f1f2ff'),
    nodeBorder: token('--diagram-node-border', '#7775dc'),
    clusterBkg: token('--diagram-cluster', '#f7f9fd'),
    clusterBorder: token('--diagram-cluster-border', '#d4dbe7'),
    edgeLabelBackground: token('--diagram-label-bg', '#fbfcff'),
    actorBkg: token('--diagram-node', '#f1f2ff'),
    actorBorder: token('--diagram-node-border', '#7775dc'),
    actorTextColor: token('--diagram-node-text', '#344056'),
    actorLineColor: token('--diagram-line', '#8490a3'),
    signalColor: token('--diagram-line', '#8490a3'),
    signalTextColor: token('--diagram-node-text', '#344056'),
    labelBoxBkgColor: token('--diagram-cluster', '#f7f9fd'),
    labelBoxBorderColor: token('--diagram-line', '#8490a3'),
    labelTextColor: token('--diagram-node-text', '#344056'),
    activationBkgColor: token('--diagram-decision', '#fff7e8'),
    activationBorderColor: token('--diagram-decision-border', '#dfa34c'),
    sequenceNumberColor: '#ffffff'
  });

  const renderAll = async () => {
    const narrow = window.innerWidth < 640;
    window.mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: 'base',
      themeVariables: { ...palette(), fontSize: '14px' },
      fontFamily: 'system-ui, -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif',
      // 收紧所有流程图的默认间距，但保留各图原有方向和节点关系。
      flowchart: { htmlLabels: true, useMaxWidth: false, curve: 'basis', nodeSpacing: narrow ? 16 : 22, rankSpacing: narrow ? 22 : 30, padding: narrow ? 6 : 8 },
      sequence: { useMaxWidth: true, wrap: true, actorMargin: narrow ? 34 : 46, messageMargin: narrow ? 24 : 32, diagramMarginX: narrow ? 12 : 24, diagramMarginY: narrow ? 12 : 18 },
      mindmap: { useMaxWidth: true }
    });
    // 逐图、按顺序渲染：某一张图语法异常时只标记该图，不阻断同页其他图；
    // 同时避免并发生成 Mermaid 临时 ID 时发生冲突。
    // On long illustrated chapters, let controls and text become interactive
    // before the whole book section has finished laying out SVGs.
    const progressive = diagrams.length > 5 && document.querySelector('script[data-lab-diagrams]');
    let yieldAt = 0;
    if (progressive) {
      for (const node of diagrams) {
        if (!node.querySelector('svg')) node.closest('.mermaid-diagram')?.setAttribute('aria-busy', 'true');
      }
    }
    for (const node of diagrams) {
      if (progressive && performance.now() >= yieldAt) {
        await new Promise(resolve => setTimeout(resolve, 0));
        yieldAt = performance.now() + 45;
      }
      const figure = node.closest('.mermaid-diagram');
      figure?.classList.remove('is-error', 'is-rendered');
      try {
        node.textContent = node.dataset.origSrc || node.textContent;
        delete node.dataset.processed;
        await window.mermaid.run({ nodes: [node], suppressErrors: false });
        if (!node.querySelector('svg')) throw new Error('Mermaid did not create SVG');
        figure?.classList.add('is-rendered');
      } catch (e) {
        console.error('[mermaid] render failed:', e);
        window.__mermaidErr = String(e && (e.message || e));
        markFailed(node);
      } finally {
        figure?.removeAttribute('aria-busy');
      }
    }
  };

  const initialTheme = document.documentElement.dataset.theme;
  await renderAll();
  if (document.documentElement.dataset.theme !== initialTheme) await renderAll();

  // 主题切换（手动 data-theme 属性或系统深浅切换）后按新配色防抖重渲染
  let rerenderTimer = null;
  const scheduleRerender = () => {
    clearTimeout(rerenderTimer);
    rerenderTimer = setTimeout(renderAll, 200);
  };
  new MutationObserver(scheduleRerender).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', scheduleRerender);
  window.addEventListener('storage', (e) => { if (!e || e.key === 'forge-theme') scheduleRerender(); });
})();
"""


# ---------------------------------------------------------------------------
# 章节拆分：把整份课程 Markdown 源按 “##” 二级标题切成若干章节(数据流第 2 步)。
# 返回值 (title, chapters)：
#   - title：源里第一个 “# ” 一级标题(书名)；
#   - chapters：[{title, body}, …]，所有 chapter 正文拼接 ≈ 去掉书名后的全文，
#     顺序与源文件一致，后续按此顺序编章节号 chapter-NN.html。
# ---------------------------------------------------------------------------
def split_chapters(text: str, fallback_title: str) -> tuple[str, list[dict[str, str]]]:
    text = repair_indented_headings(text.replace("\u200b", ""))
    # 拆章前先做两步预处理：
    #   1) repair_indented_headings 把误缩进的标题/代码围栏恢复为块级结构
    #      (与 build_hot100 共用，保证两边对“缩进标题”的判定一致)；
    #   2) 删除零宽空格 \u200b(AI 整理稿常见的隐形字符，会打断正则与标题匹配)。
    lines = text.splitlines()
    title = fallback_title
    for line in lines:
        if re.match(r"^#\s+\S", line):
            title = re.sub(r"^#\s+", "", line).replace(r"\.", ".").strip()
            break
    # 一级标题 “# xxx” 视为书名，存在多个一级标题时取第一个；
    # .replace(r"\.", ".") 还原源里被转义的反斜杠点号(如 “1\. 简介”)。
    starts: list[int] = []
    # 扫描全部 “## ” 标题行，记下它们在整份文本里的行号作为章节起点。
    # in_fence/fence 状态机跟踪 ``` 与 ~~~ 围栏：围栏内部的 “##” 属于代码示例
    # 内容，不是章节标题，必须跳过(与 check_hot100 的围栏配对判定同思路)。
    in_fence = False
    fence = ""
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if not in_fence:
                in_fence, fence = True, marker
            elif marker == fence:
                in_fence, fence = False, ""
            continue
        # (?!目录\s*$) 负向先行断言：把 “## 目录” 这类目录章节排除在章节列表外，
        # 目录信息由模块首页统一生成，不占章节号。
        if not in_fence and re.match(r"^##\s+(?!目录\s*$)\S", line):
            starts.append(index)
    chapters: list[dict[str, str]] = []
    if starts:
        # 章节之前的内容通常是书名下的学习说明；少数汇总型笔记还会在这里
        # 放一张总览 Mermaid 图。过去这里直接丢弃前导区，导致这些图既没有
        # 出现在首章，也让“源笔记图数量 = 课程页图数量”的发布校验失配。
        # 保留首个真实章节前的正文，但跳过书名和作者目录，避免把目录重复
        # 塞进首章正文。
        preamble_lines = lines[: starts[0]]
        for preamble_index, preamble_line in enumerate(preamble_lines):
            if re.match(r"^##\s+目录\s*$", preamble_line):
                preamble_lines = preamble_lines[:preamble_index]
                break
        preamble = "\n".join(
            line for line in preamble_lines if not re.match(r"^#\s+\S", line)
        ).strip()
        # 章节区间 [starts[i], starts[i+1])：到下一个标题行之间的所有行都是本章正文；
        # 最后一章的右边界是文件末尾。enumerate(..., 1) 使章节号从 1 开始。
        for number, start in enumerate(starts, 1):
            end = starts[number] if number < len(starts) else len(lines)
            heading = re.sub(r"^##\s+", "", lines[start]).strip()
            # 课程目录已经单独显示统一的两位章节序号，因此去掉源标题自带的
            # “0.”、“1.”、“6.2”一类编号，避免出现“01  0. …”的重复视觉。
            display_heading = re.sub(r"^\d+(?:\.\d+)*[.、：:)]?\s*", "", heading).strip()
            # 目录展示处的两位序号是统一编排的，源标题自带的编号(“0.”、“1.”、
            # “6.2”)在此剥掉，避免卡片/面包屑出现 “01  0. …” 这类重复编号；
            # 若剥完后标题为空(标题本身就是编号)，回退用原标题。
            heading = display_heading or heading
            body = "\n".join(lines[start + 1:end]).strip()
            if number == 1 and preamble:
                body = f"{preamble}\n\n{body}".strip()
            chapters.append({"title": heading, "body": body})
    else:
        # 源里没有任何 “## ” 章节头的兜底分支：整篇作为唯一一章，
        # 章节标题用书名 title 兜底，保证模块页至少有一张可点的卡片。
        body = "\n".join(line for line in lines if not re.match(r"^#\s+", line)).strip()
        chapters.append({"title": title, "body": body})
    return title, chapters


# ---------------------------------------------------------------------------
# 阅读副本净化(“normalize 系列”之一，数据流第 3 步)：
#   只修“章节页将看到的 Markdown 结构标记”，绝不动原始笔记文件——源文件是唯一
#   事实来源，净化损失可在下次构建时自动恢复。
# 与 build_hot100 的关系：repair_indented_headings / normalize_original_body 同属
# “源 → 展示”净化族，Hot 100 那边净化题解正文，书架这边净化章节正文；两边都遵循
# “源文件只读、产物可再生”的原则。
# ---------------------------------------------------------------------------
def normalize_chapter_markdown(text: str) -> str:
    """只修复阅读副本中的结构标记，不改动原始笔记。"""
    text = re.sub(r"(?im)^(\s*`{3,})\s*plain\s+text\s*$", r"\1text", text)
    # plain text 是 Python-Markdown 不认识的围栏语言名，统一改成 text，
    # 保证代码高亮路径一致(未知语言最终落回 TextLexer)。
    lines = text.splitlines()
    output: list[str] = []
    in_fence = False
    fence = ""
    in_math = False
    math_parts: list[str] = []
    # 数学块收集器：$$ 到 $$ 之间的所有行先攒进 math_parts，遇到结束符再合并成
    # 单行输出——数学公式要求“单行 $$…$$”，跨行内容会被 markdown 渲染时拆散。
    for line in lines:
        stripped = line.lstrip()
        if not in_math and stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            if not in_fence:
                in_fence, fence = True, marker
            elif marker == fence:
                in_fence, fence = False, ""
            output.append(line)
            continue
        if in_fence:
            output.append(line)
            continue
        if in_math:
            if "$$" in line:
                before, after = line.split("$$", 1)
                math_parts.append(before)
                output.append("$$" + " ".join(part.strip() for part in math_parts if part.strip()) + "$$" + after)
                math_parts = []
                in_math = False
            else:
                math_parts.append(line)
            continue
        # 只处理独占一行的块级 $$ 起始符(行内 $$x$$ 不在收集之列)，
        # 从该行第二个 $ 之后开始收集，直到出现另一个带 $$ 的行闭合。
        if stripped.startswith("$$") and stripped.count("$$") == 1:
            math_parts = [stripped[2:]]
            in_math = True
            continue
        # 一级标题降为二级：# 章节页的 H1 已被章节标题占用，正文里再出现 “# ”
        # 会打乱标题层级，故统一 # → ##，保持 H1→H2→H3 的语义顺序。
        if re.match(r"^#\s+\S", line):
            line = "## " + line[2:]
        # 行内代码中的 ``**kwargs`` / ``**data`` 不是 Markdown 强调符。
        # 只检查反引号代码区间之外的文本，避免在行尾错误补上 ``**``。
        # 按反引号把行切成“代码片段/普通文本”交替段，只统计普通文本里的 **，
        # 避免把 ``**kwargs`` 这类行内代码误判成未闭合的加粗符号。
        visible_parts = re.split(r"(`+[^`]*`+)", line)
        markdown_text = "".join(visible_parts[::2])
        # 偶数个 ** 意味着漏了闭合(源笔记/AI 整理稿常见)，行尾补一个 ** 兜底，
        # 否则 markdown 渲染时未闭合的加粗会从行尾吞掉后半行内容。
        if markdown_text.count("**") % 2 == 1:
            line = line.rstrip() + "**"
        output.append(line)
    if in_math:
        # 文件遍历完仍未遇到闭合 $$ 时，把攒下的内容原样追回，保证不丢正文。
        output.extend(["$$", *math_parts])
    return "\n".join(output)


# ---------------------------------------------------------------------------
# 本地链接改写(数据流关键环节之一，见 build() 调用处)：
#   - 指向其他课程 .md 的链接 → 改写为 ../<模块id>/index.html(跨模块互链)；
#   - 指向本地图片/附件/文件的链接 → 把文件复制进本模块 assets/，文件名加
#     sha1 前缀做内容寻址(天然去重 + 缓存失效)，链接改写为相对地址；
#   - http(s): / data: 外链与目标不存在的文件原样保留，不做任何处理。
# 参数：source 是当前源笔记的路径(决定相对链接的基准目录)；assets_dir 是当前
#       模块的资产目录；source_modules 是“源文件绝对路径 → 模块 id”映射，
#       由 build() 从登记表构建，供 .md 互链改写使用。
# ---------------------------------------------------------------------------
def rewrite_local_links(text: str, source: Path, assets_dir: Path, source_modules: dict[Path, str]) -> str:
    # Markdown 图片/链接语法统一形状：![alt](url) 或 [text](url)，
    # 只摘取 () 里的目标；尖括号包裹的 URL(<url>)一并剥掉。
    pattern = re.compile(r"(!?\[[^\]]*\]\()([^)]+)(\))")

    def replace(match: re.Match[str]) -> str:
        raw = match.group(2).strip().strip("<>")
        if re.match(r"^(?:https?:|data:)", raw, re.I):
            return match.group(0)
        # 先把 URL 做百分号解码(unquote：中文/空格文件名在源里常被编码)，
        # 再基于源文件所在目录解析出绝对路径，避免跨目录相对路径计算错误。
        # Keep the linked curriculum navigable both in the source books and on the shelf.
        if raw.endswith(".md#case-417"):
            chapter_source = (source.parent / unquote(raw.split("#")[0])).resolve()
            module = source_modules.get(chapter_source)
            if module in transformer_labs.CASE_STUDIES:
                _, chapter, _ = transformer_labs.CASE_STUDIES[module]
                return f"{match.group(1)}../{module}/chapter-{chapter:02d}.html#case-417{match.group(3)}"
        target = (source.parent / unquote(raw)).resolve()
        # 兜底：单行本/ 等收纳层会让"以书籍根(books/)为基准书写的跨书相对链接"解析失败，
        # 此时改按 books 根再解一次（./ 或 ../ 点前缀剥掉一层后再拼）。
        if not source.parent.name == "books" and not target.is_file():
            books_root = next((p for p in source.parents if p.name == "books"), source.parent)
            rel_candidate = unquote(raw).lstrip("./").lstrip("../")
            # 候选①：books/<相对路径>（书的平铺时代写法）；候选②：books/单行本/<名>（单行本收纳层）。
            for base in (books_root, books_root / "单行本"):
                alt = (base / rel_candidate).resolve()
                if alt.is_file():
                    target = alt
                    break
        # 目标是另一门课程的 .md：链接指向目标模块的 index.html，
        # 让书架内章节之间可以互相跳转，而不是暴露源文件的相对路径。
        if target.suffix.lower() == ".md" and target in source_modules:
            return f"{match.group(1)}../{source_modules[target]}/index.html{match.group(3)}"
        if not target.is_file():
            return match.group(0)
        # 普通资源(图片/附件)：sha1(绝对路径)[:10] 做内容寻址前缀，同名不同内容
        # 的文件互不覆盖；非法字符替换后再拷入 assets，链接改写为 assets/<name>。
        digest = hashlib.sha1(str(target).encode("utf-8")).hexdigest()[:10]
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", target.name).strip("-") or f"asset{target.suffix}"
        destination = assets_dir / f"{digest}-{safe_name}"
        destination.parent.mkdir(parents=True, exist_ok=True)

        # 静态图优先转 WebP（内容寻址，已存在则跳过转换，只补记尺寸）
        if Image is not None and target.suffix.lower() in _WEBP_EXTS:
            stem = re.sub(r"[^A-Za-z0-9._-]+", "-", target.stem).strip("-") or "asset"
            webp_path = assets_dir / f"{digest}-{stem}.webp"
            converted = False
            if not webp_path.exists():
                try:
                    with Image.open(target) as img:
                        rgb = img.convert("RGB")
                        width, height = rgb.size
                        if max(width, height) > _WEBP_MAX_DIM:
                            scale = _WEBP_MAX_DIM / max(width, height)
                            rgb = rgb.resize(
                                (max(1, int(width * scale)), max(1, int(height * scale))),
                                Image.LANCZOS,
                            )
                        rgb.save(webp_path, "WEBP", quality=_WEBP_QUALITY, method=4)
                        _IMAGE_DIMS[webp_path.name] = rgb.size
                        converted = True
                except Exception:  # noqa: BLE001  转换失败退回原图复制
                    if webp_path.exists():
                        webp_path.unlink()
            if converted or webp_path.exists():
                if webp_path.name not in _IMAGE_DIMS:
                    try:
                        with Image.open(webp_path) as im2:
                            _IMAGE_DIMS[webp_path.name] = im2.size
                    except Exception:  # noqa: BLE001
                        pass
                return f"{match.group(1)}assets/{webp_path.name}{match.group(3)}"

        shutil.copy2(target, destination)
        return f"{match.group(1)}assets/{destination.name}{match.group(3)}"

    return pattern.sub(replace, text)


# ---------------------------------------------------------------------------
# Mermaid 源码 → 统一图表 HTML。
# 职责：把源笔记里的 mermaid 围栏内容包成 <figure class="mermaid-diagram">。
# 为什么先转义：Mermaid 源码里可能含 HTML 特殊字符，直接内联会被浏览器当成
# 标签解析——先 html.escape 再放进 <pre>，渲染由浏览器端 MERMAID_JS 接管。
# data-diagram-type 取源码首词(flowchart/sequenceDiagram/mindmap/graph…)，
# 供 CSS 按图表类型定制配色；渲染失败时用户看到 figcaption 里的提示文案。
# ---------------------------------------------------------------------------
def mermaid_figure(source: str) -> str:
    """把 Mermaid 源码转成统一的图表 HTML，源码先转义防止注入。"""
    source = source.replace("\xa0", " ").strip()
    safe_source = html.escape(source, quote=False)
    # 单图配置指令可以位于 Mermaid 源码开头；识别类型时跳过它，避免
    # 带 %%{init: ...}%% 的流程图丢失按图类型设置的配色与无障碍标签。
    source_without_directives = re.sub(r"%%\{.*?\}%%", "", source, flags=re.DOTALL).lstrip()
    diagram_type = (
        source_without_directives.split(None, 1)[0]
        if source_without_directives
        else "diagram"
    )
    label = {
        "flowchart": "流程图",
        "graph": "流程图",
        "sequenceDiagram": "时序图",
        "mindmap": "思维导图",
    }.get(diagram_type, "图表")
    return (
        f'<figure class="mermaid-diagram" data-diagram-type="{html.escape(diagram_type)}">'
        f'<pre class="mermaid" aria-label="{label}">{safe_source}</pre>'
        '<figcaption class="mermaid-error">图表未能渲染，请重新打开本页。</figcaption>'
        "</figure>"
    )


# 全局代码围栏匹配正则(跨函数复用)：捕获围栏语言(info 组)与围栏源码
# (source 组)，允许围栏行带缩进；详见 render_markdown 的
# “围栏 → 占位符 → 还原”机制。
# fence 组反向引用保证开栏与收栏的反引号数量一致：这样 ```` 包着 ```python 的
# 嵌套写法(正文里举 SKILL.md 之类 Markdown 例子时会用到)才能整块吃进来，
# 否则内层围栏会被当成开栏，占位符掉进代码里换不回来，构建直接报错。
FENCE_BLOCK = re.compile(
    r"(?ms)^[ \t]*(?P<fence>`{3,})(?P<info>[^\n`]*)\r?\n"
    r"(?P<source>.*?)^[ \t]*(?P=fence)[ \t]*\r?\n?"
)


# ---------------------------------------------------------------------------
# 代码着色(“加色”环节)：用 Pygments 按语言选 lexer 高亮。
# 语言名写进 data-lang 属性，CSS 据此做专属配色(见 LIBRARY_CSS 里
# data-lang="java" 的整套 Java 配色规则)；未知语言/空语言用 TextLexer 兜底，
# 失败不抛异常，保证单个代码块异常不影响整页生成。
# ---------------------------------------------------------------------------
# 围栏语言名 → Pygments lexer 名的别名表。常见写法（如 tsx/mts/cts）并不是
# Pygments 的注册名，直接交给 get_lexer_by_name 会抛 ClassNotFound 而退回纯文本；
# 这里显式映射到等价 lexer，保证代码块仍能着色（data-lang 仍保留原写法）。
_LEXER_ALIASES = {
    "tsx": "typescript",
    "mts": "typescript",
    "cts": "typescript",
    "mjs": "javascript",
    "cjs": "javascript",
    "sh": "bash",
    "shell": "bash",
}


def highlight_code(lang: str, source: str) -> str:
    """用 Pygments 给代码上色，并带上语言标记，便于按语言定制配色。"""
    key = (lang or "").strip().lower()
    try:
        lexer = get_lexer_by_name(_LEXER_ALIASES.get(key, key)) if key else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    body = pygments_highlight(source, lexer, HtmlFormatter(nowrap=True))
    if lang:
        return (
            f'<div class="codehilite" data-lang="{html.escape(lang, quote=True)}">'
            f'<pre><code class="language-{html.escape(lang)}">{body}</code></pre></div>'
        )
    return f'<div class="codehilite"><pre><code>{body}</code></pre></div>'


# ---------------------------------------------------------------------------
# Markdown → HTML 主渲染管线(数据流第 4 步)：
#   数学预处理 → 围栏换占位符 → markdown.markdown() → 还原占位符。
# 占位符机制的原因：Python-Markdown 的 fenced_code 扩展会把代码块渲染成没有
# 语言标记的 <pre><code>，而我们需要 Pygments 上色(→@@CODE n@@)与 Mermaid
# 图表(→@@MMD n@@)的自定义 HTML；先把围栏整体替换成带编号的占位符文本，
# 渲染完成后再按编号还原，语言标记就不会在转换中丢失。
# ---------------------------------------------------------------------------
def autolink_bare_urls(text: str) -> str:
    """把正文里的裸 URL 转成 Markdown 链接，让读者可以直接点击。

    为什么放在渲染管线里而不是逐篇改源笔记：裸 URL 是笔记的常见写法
    （尤其是“原始链接”清单），逐处手工包 []() 既容易漏、也会让源笔记
    变脏。这里在 markdown 渲染前统一转换，一次修复全站。

    跳过范围（避免破坏代码/已有链接）：
      · 行内代码 `...`（反引号包裹的内容原样保留）
      · 已有 Markdown 链接/图片 [text](url) 的目标部分
      · 尖括号自动链接 <https://...>
      · 图片/附件以外的纯文本行内出现（本函数只处理裸文本）
    """
    # 1) 先把行内代码与已有链接整体挪走，处理完再放回，避免误伤。
    stash: list[str] = []

    def stash_it(match: re.Match[str]) -> str:
        stash.append(match.group(0))
        return f"\x00{len(stash) - 1}\x00"

    # 只保护“行内代码”与“Markdown 链接/图片”，代码围栏此时已是占位符。
    text = re.sub(r"`[^`\n]+`", stash_it, text)
    text = re.sub(r"!?\[[^\]]*\]\([^)]*\)", stash_it, text)
    text = re.sub(r"<https?://[^>\s]+>", stash_it, text)

    # 2) 裸 URL 转为 [url](url)。结尾的标点（中英文句号/逗号/括号）不属于 URL。
    def linkify(match: re.Match[str]) -> str:
        url = match.group(0)
        tail = ""
        while url and url[-1] in ".,;:!?)]}>，。；：！？、）】」”’":
            tail = url[-1] + tail
            url = url[:-1]
        if not url or len(url) < 10:
            return match.group(0)
        return f"[{url}]({url}){tail}"

    text = re.sub(r"https?://[^\s<>\"'\x00]+", linkify, text)

    # 3) 还原被保护的内容。
    def restore(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        return stash[idx] if idx < len(stash) else match.group(0)

    return re.sub(r"\x00(\d+)\x00", restore, text)


def render_markdown(text: str) -> str:
    prepared = render_math_in_markdown(text)
    # 渲染前把所有 ``` 围栏换成占位符：Mermaid 走图表，其余代码走 Pygments，
    # 这样既能给代码块标上语言（data-lang），又不会丢失 Mermaid 的语言标记。
    # 数学预处理先行：build_html_site.render_math_in_markdown 自带围栏/行内代码
    # 跳过逻辑，之后再统一处理 ``` 围栏，两个处理器的边界不会互相干扰。
    figures: list[str] = []
    code_blocks: list[tuple[str, str]] = []

    # protect_fence 是 FENCE_BLOCK.sub 的回调：mermaid 围栏进 figures 表，
    # 其余代码进 code_blocks 表，正文里只留一个 @@MMD n@@ / @@CODE n@@ 占位。
    def protect_fence(match: re.Match[str]) -> str:
        info = match.group("info").strip()
        lang = info.split(None, 1)[0] if info else ""
        source = match.group("source")
        if lang == "mermaid":
            figures.append(mermaid_figure(source))
            return f"\n\n@@MMD{len(figures) - 1}@@\n\n"
        code_blocks.append((lang, source))
        return f"\n\n@@CODE{len(code_blocks) - 1}@@\n\n"

    prepared = FENCE_BLOCK.sub(protect_fence, prepared)
    # 裸 URL 自动转链接：此时代码围栏已换成占位符，行内代码由本函数自行保护，
    # 因此不会把代码里的 URL 变成链接。
    prepared = autolink_bare_urls(prepared)
    # 标准扩展组合；代码围栏此时已被占位符顶替，fenced_code 只兜底处理
    # 极少数没被正则捕获的裸围栏。
    rendered = markdown.markdown(
        prepared,
        extensions=["extra", "sane_lists", "fenced_code", "tables", "toc"],
    )
    # 还原阶段：markdown 会把占位符包进 <p>@@CODE0@@</p>，正则连同 <p> 一起换回
    # 渲染好的 <div class="codehilite"> / <figure>；编号越界说明索引错位、
    # 残留占位符说明 HTML 被解析吞掉——两种情况都直接抛错，宁可构建失败
    # 也不产出损坏页面。
    def restore_placeholders(rendered: str, kind: str, items: list[str]) -> str:
        pattern = re.compile(rf"<p>@@{kind}(\d+)@@</p>")
        restored = pattern.sub(lambda m: items[int(m.group(1))] if int(m.group(1)) < len(items) else m.group(0), rendered)
        leftovers = re.findall(rf"@@{kind}\d+@@", restored)
        if leftovers:
            raise RuntimeError(f"章节占位符未替换干净：{leftovers[:3]}")
        return restored

    rendered = restore_placeholders(
        rendered, "CODE", [highlight_code(lang, source) for lang, source in code_blocks]
    )
    rendered = restore_placeholders(rendered, "MMD", figures)
    return rendered


def _render_chapter_body_worker(job: tuple[str, str]) -> tuple[str, str]:
    """子进程执行：渲染单个章节正文 Markdown → HTML，返回 (chapter_id, html)。"""
    chapter_id, prepared = job
    return chapter_id, render_markdown(prepared)


def mark_cross_page_links(page: str) -> str:
    """统一处理书架静态 HTML 的普通跨页链接。

    同页锚点、javascript/mailto/tel 链接和带 download 的浏览器原生下载行为
    保持不变；其余页面导航和外链使用新标签页及安全 rel。
    """
    from html.parser import HTMLParser

    line_starts = [0]
    for match in re.finditer("\\n", page):
        line_starts.append(match.end())
    replacements: list[tuple[int, int, str]] = []

    class _LinkParser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag.lower() != "a":
                return
            raw = self.get_starttag_text() or ""
            attrs_map = {name.lower(): (value or "") for name, value in attrs}
            href = attrs_map.get("href", "").strip()
            lowered = href.lower()
            if (
                not href
                or href.startswith("#")
                or lowered.startswith(("javascript:", "mailto:", "tel:"))
                or "download" in attrs_map
                # 显式声明了打开策略的链接保持原样，运行时由
                # navigation-policy.js 按声明分流（与 build_html_site 一致）。
                or "data-navigation-policy" in attrs_map
            ):
                return
            # 同一 HTML 可能被重复构建，先移除旧属性再写入唯一规范值，保证幂等。
            updated = re.sub(r"\s+target\s*=\s*(['\"]).*?\1", "", raw, flags=re.I)
            updated = re.sub(r"\s+rel\s*=\s*(['\"]).*?\1", "", updated, flags=re.I)
            updated = updated[:-1] + ' target="_blank" rel="noopener noreferrer">'
            line, column = self.getpos()
            start = line_starts[line - 1] + column
            replacements.append((start, start + len(raw), updated))

    parser = _LinkParser(convert_charrefs=False)
    parser.feed(page)
    for start, end, replacement in reversed(replacements):
        page = page[:start] + replacement + page[end:]
    return page


# 公共顶栏(书架首页/搜索页/模块页/章节页共用)：prefix 是相对路径深度——
# 首页传 "."、二级页面传 ".."，据此拼出到书架首页/搜索页/Hot 100 站/维护指南的链接。
def topbar(prefix: str = "..", current: str = "") -> str:
    brand_current = ' aria-current="page"' if current == "学习书架" else ""
    links = (
        # 品牌名「学习书架」在左侧已作为首页入口，导航里不再重复。
        ("我的收藏", f"{prefix}/../pages/favorites.html"),
        ("全文搜索", f"{prefix}/search.html"),
        ("Hot 100", f"{prefix}/../index.html"),
    )
    nav = "".join(
        f'<a href="{href}"' + (' aria-current="page"' if label == current else "") + f'>{html.escape(label)}</a>'
        for label, href in links
    )
    # 左侧固定「← 中控台」返回入口：全站统一的上级导航，
    # 品牌名跳书架首页，右侧是同级功能入口。
    back = (f'<a class="topbar-back" href="{prefix}/../cockpit.html">← 中控台</a>')
    return f'<header class="topbar">{back}<a class="brand" href="{prefix}/index.html"{brand_current}>学习书架</a><nav aria-label="主导航">{nav}</nav></header>'


# 页面 HTML 外壳：统一 lang/字符集/响应式 viewport/明暗色声明，标题做 HTML 转义，
# 书架 CSS 使用独立缓存版本；其余脚本继续使用 ASSET_VERSION；
# scripts 参数追加页面尾部 JS(如章节页的 Mermaid 运行库与渲染驱动)。
def document(
    title: str,
    body: str,
    css_href: str,
    scripts: str = "",
    *,
    css_version: str | None = None,
    extra_head: str = "",
) -> str:
    # 图片：懒加载 + 显式宽高。
    # 懒加载让视口外图片滚动到才加载；宽高用构建期记录的 WebP 实际尺寸，
    # 避免图片加载完成前把正文往下顶（CLS）。
    def _decorate_img(match: "re.Match[str]") -> str:
        tag = match.group(0)
        extra = []
        if "loading=" not in tag:
            extra.append('loading="lazy"')
        if "decoding=" not in tag:
            extra.append('decoding="async"')
        if "width=" not in tag:
            src_match = re.search(r'src="([^"]+)"', tag)
            if src_match:
                dims = _IMAGE_DIMS.get(src_match.group(1).rsplit("/", 1)[-1])
                if dims:
                    extra.append(f'width="{dims[0]}"')
                    extra.append(f'height="{dims[1]}"')
        if not extra:
            return tag
        return tag.replace("<img", "<img " + " ".join(extra), 1)

    body = re.sub(r"<img\b[^>]*>", _decorate_img, body)
    asset_base = css_href.rsplit("assets/", 1)[0] + "assets" if "assets/" in css_href else "assets"
    time_asset_base = "../assets" if asset_base == "assets" else "../../assets"
    css_version = css_version or (
        LIBRARY_STYLE_VERSION if css_href.rstrip("/").endswith("library.css") else ASSET_VERSION
    )
    ai_assets = (
        f'<script src="{time_asset_base}/time-utils.js?v=2"></script>'
        f'<script src="{time_asset_base}/guest-auth.js?v=3"></script>'
        f'<script src="{time_asset_base}/ui.js?v={ASSET_VERSION}" defer></script>'
        # 导航策略构建期写入：离线（file://）打开时服务端不注入，书架页顶栏
        # /面包屑/上一章下一章才不会被历史 target=_blank 全部新开标签。
        f'<script src="{time_asset_base}/navigation-policy.js?v=2" defer></script>'
        f'<link rel="stylesheet" data-interviewforge-ai href="{asset_base}/ai-launcher.css?v={DELIVERED_ASSET_VERSIONS["ai-launcher.css"]}">'
        f'<script src="{asset_base}/ai-page-context.js?v={DELIVERED_ASSET_VERSIONS["ai-page-context.js"]}" defer data-interviewforge-ai></script>'
        f'<script src="{asset_base}/ai-launcher.js?v={DELIVERED_ASSET_VERSIONS["ai-launcher.js"]}" defer data-interviewforge-ai></script>'
    )
    page = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><title>{html.escape(title)}</title><link rel="stylesheet" href="{css_href}?v={css_version}">{extra_head}{ai_assets}</head><body class="auth-checking">{body}
<script>
/* Esc 返回上级：章节→模块→书架→中控台。输入框/弹窗内不触发。 */
(function(){{
  function parentOf(){{
    var path=location.pathname;
    // 顺序很重要：先匹配更具体的章节页，再搜模块页，最后才是搜索页
    // 章节页：/library/<module>/chapter-NN.html → 同目录模块首页
    if(/\/library\/[^/]+\/chapter-\d+\.html$/.test(path))return 'index.html';
    // 搜索页：/library/search.html → 书架
    if(/\/library\/search\.html$/.test(path))return 'index.html';
    // 模块首页：/library/<module>/index.html → 书架（注意是两层）
    if(/\/library\/[^/]+\/index\.html$/.test(path))return '../index.html';
    return null;
  }}
  document.addEventListener('keydown',function(e){{
    if(e.key!=='Escape')return;
    if(document.querySelector('[role="dialog"]:not([hidden])'))return;
    var el=document.activeElement,tag=el?(el.tagName||'').toLowerCase():'';
    if(tag==='input'||tag==='textarea'||tag==='select'||(el&&el.isContentEditable))return;
    var target=parentOf();
    if(target){{e.preventDefault();location.href=target;}}
  }});
}})();
</script>
{scripts}</body></html>'''
    return mark_cross_page_links(page)


def chapter_topic_navigation(raw_chapters: list[dict[str, object]], current_index: int) -> str:
    """Render the current book's chapter list for the left reader rail."""
    items: list[str] = []
    for chapter_index, chapter in enumerate(raw_chapters, 1):
        current = chapter_index == current_index
        active_class = " current" if current else ""
        current_attr = ' aria-current="page"' if current else ""
        items.append(
            f'<a class="shelf-topic-link{active_class}" href="chapter-{chapter_index:02d}.html"{current_attr}>'
            f'<span class="shelf-topic-number">{chapter_index:02d}</span>'
            f'<span class="shelf-topic-label">{html.escape(str(chapter["title"]))}</span></a>'
        )
    return (
        '<details class="shelf-topic-rail" open><summary><span>本专题目录</span>'
        f'<span class="shelf-topic-count">{len(raw_chapters)} 章</span></summary>'
        '<nav class="shelf-topic-links" aria-label="本专题章节">'
        + "".join(items)
        + "</nav></details>"
    )


def apply_chapter_reader_layout(reader: str, topic_navigation: str) -> str:
    """Attach the topic rail and Hot100-style three-column shell to a chapter page."""
    shell_class = "chapter-shell site-shell-cols"
    reader = _replace_required(
        reader,
        '<div class="shell">',
        f'<div class="shell {shell_class}">',
        "章节三栏外壳",
    )
    main_match = re.search(r'<main class="reader"', reader)
    if main_match is None:
        raise RuntimeError("章节专题导航模板锚点缺失：<main class=\"reader\"")
    reader = reader[: main_match.start()] + topic_navigation + "\n" + reader[main_match.start() :]
    reader, reader_grid_count = re.subn(
        r'class="reader-grid[^\"]*"', 'class="reader-grid"', reader, count=1
    )
    if reader_grid_count != 1:
        raise RuntimeError('章节正文网格模板锚点缺失：class="reader-grid"')
    right_rail = re.search(
        r'<aside class="sol-rail sol-rail-right shelf-page-rail".*?</aside>',
        reader,
        flags=re.DOTALL,
    )
    if right_rail:
        rail_html = right_rail.group(0)
        reader = reader[: right_rail.start()] + reader[right_rail.end() :]
    else:
        rail_html = (
            '<aside class="sol-rail sol-rail-right shelf-page-rail" aria-label="本页目录">'
            '<div class="sol-rail-title">本页目录</div>'
            '<div class="toc"><ul><li class="toc-empty">本页暂无小节</li></ul></div></aside>'
        )
    reader = _replace_required(
        reader,
        '</main></div>',
        f'</main>{rail_html}</div>',
        "章节右侧目录挂载",
    )
    return reader


# 摘要文本清洗(章节摘要/模块简介共用)：剥掉 markdown 图片语法、链接只留显示
# 文字、去掉 ` * _ > # 等强调/引用/标题符号，连续空白压成单空格——
# 保证摘要/简介是一句可读的纯文本，不会把语法符号漏进卡片。
def clean_summary_line(line: str) -> str:
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
    cleaned = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cleaned)
    cleaned = re.sub(r"[`*_>#]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


# 摘要收尾：先去掉句尾的“连接性标点”(冒号/逗号等，避免整段以半截句结束)；
# 长度超限时在 limit 附近截断并补 “…”；若末尾不是句号类标点则补 “。”，
# 让卡片摘要读起来是完整的一句。
def finish_summary(text: str, limit: int) -> str:
    text = text.rstrip("，。、；：:,; ")
    if len(text) > limit:
        text = text[:limit].rstrip("，。、；：:,; ") + "…"
    if text and text[-1] not in "。！？!?…":
        text += "。"
    return text


# ---------------------------------------------------------------------------
# 章节摘要(模块页卡片的 intro 文案，默认 ≤56 字)。
# 提取规则与“坑”：
#   - 跳过标题行、代码围栏、表格行、分隔线；列表项只在“开头”被跳过
#     (先决条件清单常以列表开头，不适合当摘要)；
#   - 正文通常先是一两句导语再空行，故遇到第一个空行即截断；
#   - 首句太长时整句丢弃、继续看下一句(parts 为空时)，避免摘要从半句开始；
#   - 累计长度达标即停，整段拼接后统一去句尾冒号/逗号(见 finish_summary)。
# 与 clean_search_text 的差异：这里是“一句话”，那里是“全文”，
# 服务于不同 UI(卡片简介 vs 搜索命中文本)。
# ---------------------------------------------------------------------------
def chapter_summary(body: str, limit: int = 56) -> str:
    """从章节正文提取一句简短摘要；跳过分隔线、代码、表格与残缺半句。"""
    parts: list[str] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped:
            if parts:
                break
            continue
        if stripped.startswith(("|", "#")):
            continue
        if re.fullmatch(r"[-*_]{3,}", stripped):
            continue
        if not parts and re.match(r"^[-*] |^\d+[.、]", stripped):
            continue
        cleaned = clean_summary_line(stripped)
        if not cleaned or len(cleaned) <= 1:
            continue
        parts.append(cleaned)
        if sum(len(part) for part in parts) >= limit:
            break
    # 拼接后统一去掉句尾冒号/逗号等连接性标点，避免整段被弹空。
    text = " ".join(parts).rstrip("，。、；：:,; ")
    return finish_summary(text, limit)


# ---------------------------------------------------------------------------
# 模块简介(模块首页的 about 文案)：从源笔记“开头的一段话”里自动提取，
# 规则比章节摘要宽松——直到第一个 “##” 之前的所有普通段落都算数。
# 数据流：登记表里人工维护的 about 优先级更高(见 build() 模块 dict 组装处)，
# 本函数只在未登记时兜底；这是“人工文案优先、自动提取兜底”的双轨设计。
# 坑：结尾为 “： , ;” 等连接性标点的行整行弹掉，防止简介以“核心内容：”
# 这类半截句收尾；一级标题行(“# xxx”)跳过，避免把书名重复进简介。
# ---------------------------------------------------------------------------
def module_about(text: str, fallback: str, limit: int = 88) -> str:
    """提取源笔记开头的一句话作为模块简介，失败时使用兜底文案。"""
    parts: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"^#{2,}\s", stripped):
            break
        if stripped.startswith("#"):
            continue
        if not stripped:
            if parts:
                break
            continue
        if stripped.startswith(("```", "~~~", "|")):
            continue
        cleaned = clean_summary_line(stripped)
        if cleaned:
            parts.append(cleaned)
        if sum(len(part) for part in parts) >= limit:
            break
    while parts and parts[-1][-1] in "：:,，;；":
        parts.pop()
    text_summary = " ".join(parts)
    if not text_summary:
        return fallback
    return finish_summary(text_summary, limit)


# ---------------------------------------------------------------------------
# 模块首页前端脚本(module_index_page 把它注入模块页 <script>，并替换占位符)。
# 数据流与职责：
#   - 启动时并发 GET /api/library + /api/daily(module=…)，取模块/章节进度、
#     轮次、到期复习日程；接口不可达则降级为静态浏览模式(只读、按钮禁用、
#     提示当前无法连接学习服务)；
#   - renderCards：按 搜索词 / 专题下拉 / 轮次状态(新/一轮/多轮/待复习)过滤；
#   - 点“完成一轮”→ POST /api/content/complete；Hot 100 题解章节走
#     /api/complete 并带 problem_id(学习记录与 Hot 100 站共享)；
#   - renderDue：渲染“本模块待复习”清单，逾期标橙、含下次复习日期；
#   - state.data 结构 {modules:{…}, contents:{…}} 与 /api/library 的返回
#     结构一一对应，是前端与 study_server 之间的数据契约。
# 注入点：__MODULE_ID__ / __CHAPTERS_JSON__ / __TOPICS_JSON__。
# ---------------------------------------------------------------------------
MODULE_PAGE_JS = r"""<script>
const moduleId="__MODULE_ID__";
const chapters=__CHAPTERS_JSON__;
const topics=__TOPICS_JSON__;
const hasTopics=topics.length>0;
const grid=document.getElementById('chapterGrid');
const empty=document.getElementById('empty');
const search=document.getElementById('search');
const topic=document.getElementById('topic');
const difficulty=document.getElementById('difficulty');
const status=document.getElementById('status');
const toast=document.getElementById('toast');
const topicWrap=document.getElementById('topicWrap');
const connection=document.getElementById('connection');
const serverNotice=document.getElementById('serverNotice');
const serverRetry=document.getElementById('serverRetry');
const moduleDue=document.getElementById('moduleDue');
const moduleDueList=document.getElementById('moduleDueList');
const guestAuth=window.InterviewForgeGuestAuth;
let authStatus='checking';
const state={online:false,data:{modules:{},contents:{}},due:{today:'',items:{}}};
function fetchWithTimeout(input,options,timeout=12000){
  const controller=new AbortController();
  const request=Object.assign({},options||{},{signal:controller.signal});
  const timer=setTimeout(()=>controller.abort(),timeout);
  return fetch(input,request).finally(()=>clearTimeout(timer));
}
function paintAuthState(session){
  authStatus=session&&session.status||'error';
  document.body.classList.remove('auth-checking','is-authenticated','is-guest','auth-error');
  document.body.classList.add(authStatus==='authenticated'?'is-authenticated':authStatus==='guest'?'is-guest':'auth-error');
  const guestMode=document.getElementById('guestMode');
  guestMode.hidden=authStatus==='authenticated';
  document.getElementById('guestModeTitle').textContent=authStatus==='error'?'登录状态暂未确认':'游客模式';
  document.getElementById('guestModeCopy').textContent=authStatus==='error'
    ?'章节内容仍可直接阅读。当前网络暂时无法确认账号状态，可稍后重试，或先登录/注册；完成后会回到本页。'
    :'本模块所有章节均可直接阅读；登录后可记录轮次、收藏、安排复习并使用 AI。';
  const page=location.pathname+location.search+location.hash;
  document.getElementById('guestLoginLink').href=guestAuth.authHref('../../pages/login.html',page);
  document.getElementById('guestRegisterLink').href=guestAuth.authHref('../../pages/register.html',page);
  status.disabled=authStatus!=='authenticated';
  if(authStatus!=='authenticated'){
    state.online=false;
    connection.classList.remove('online');
    connection.textContent=authStatus==='error'?'账号状态未确认 · 章节可阅读':'游客模式 · 章节可阅读';
    renderCards();
  }
}
async function requireAuthenticated(feature){
  try{await guestAuth.requireUser(feature);return true}catch(_){return false}
}
if(!hasTopics){topicWrap.hidden=true;topicWrap.style.display='none'}
topics.forEach(name=>{const option=document.createElement('option');option.value=name;option.textContent=name;topic.appendChild(option)});
function esc(value){return String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))}
function localTime(value){if(!value)return '尚无记录';return InterviewForgeTime.formatDateTime(value,{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})}
function moduleInfo(){return state.data.modules[moduleId]||{completed:0,total:chapters.length}}
function contentInfo(id){return state.data.contents[id]||{rounds:0,last_activity_at:null}}
function dueInfo(id){return state.due.items[id]||null}
function renderDue(){
  if(!moduleDue)return;
  const due=state.due.items;
  const items=chapters.filter(c=>due[c.id]).map(c=>({...c,due:due[c.id],overdue:due[c.id]<state.due.today}));
  const overdueCount=items.filter(item=>item.overdue).length;
  const head=moduleDue.querySelector('.due-summary');
  if(head)head.textContent=items.length?`本模块 ${items.length} 章到期${overdueCount?`（逾期 ${overdueCount}）`:''}，完成一轮后自动推进下次复习。`:'';
  moduleDueList.className='due-list'+(items.length>3?' is-scrollable':'');
  moduleDueList.innerHTML=items.length?items.map(item=>`<div class="due-item ${item.overdue?'due-overdue':''}"><a href="${esc(item.href)}" target="_blank" rel="noopener noreferrer" title="${esc(item.title)}">${esc(item.title)}</a><span class="due-date">${item.overdue?`逾期 ${esc(item.due)}`:`今日 ${esc(item.due)}`}</span></div>`).join(''):'<div class="due-empty">本模块暂无到期章节，完成一轮后会自动出现在这里。</div>';
}
function updateStats(){
  const info=moduleInfo();
  const rounds=chapters.reduce((sum,c)=>sum+Number(contentInfo(c.id).rounds||0),0);
  document.getElementById('completedCount').textContent=info.completed;
  document.getElementById('totalRounds').textContent=rounds;
  const percent=Math.round(info.completed/info.total*100);
  document.getElementById('progress').style.width=`${percent}%`;
  document.getElementById('progressText').textContent=`${info.completed} / ${info.total}`;
  document.getElementById('progressBar').setAttribute('aria-valuenow',String(info.completed));
}
function renderCards(){
  const query=search.value.trim().toLowerCase();
  const personal=authStatus==='authenticated'&&state.online;
  const list=chapters.filter(c=>{
    const rounds=Number(contentInfo(c.id).rounds||0);
    const due=dueInfo(c.id);
    const isDue=Boolean(due);
    const text=`${c.title} ${c.intro||''} ${c.method||''} ${c.category||''}`.toLowerCase();
    const matchesText=!query||text.includes(query);
    const matchesTopic=!hasTopics||!topic.value||c.category===topic.value;
    const matchesStatus=!status.value||(status.value==='new'&&rounds===0)||(status.value==='once'&&rounds===1)||(status.value==='repeat'&&rounds>=2)||(status.value==='due'&&isDue);
    const matchesDifficulty=!difficulty||!difficulty.value||c.difficulty===difficulty.value;
    return matchesText&&matchesTopic&&matchesStatus&&matchesDifficulty;
  });
  grid.innerHTML=list.map(c=>{
    const info=contentInfo(c.id);const rounds=Number(info.rounds||0);
    const due=dueInfo(c.id);const overdue=due&&due<state.due.today;
    const meta=[];
    if(c.category)meta.push(`<span class="pill">${esc(c.category)}</span>`);
    if(c.difficulty)meta.push(`<span class="difficulty-${c.difficulty}">${esc(c.difficulty)}</span>`);
    const dueBadge=personal&&due?`<span class="due-pill ${overdue?'overdue':''}">${overdue?'逾期':'待复习'}</span>`:'';
    const personalStatus=personal?`<span class="round-count">${rounds} 轮</span>${dueBadge}`:'<span class="guest-read-note">公开阅读</span>';
    const actions=personal
      ?`<div class="card-actions"><span class="last-study">最近：${localTime(info.last_activity_at)}</span><button class="round-button" type="button" data-chapter="${esc(c.id)}" ${state.online?'':'disabled'}>完成一轮</button></div>`
      :`<div class="card-actions"><span class="last-study">登录后可记录学习轮次与复习。</span><a class="round-button" href="${guestAuth.authHref('../../pages/login.html')}">登录后记录</a></div>`;
    return `<article class="chapter-card ${personal&&rounds?'studied':''}"><div class="card-head"><h2><a href="${esc(c.href)}" target="_blank" rel="noopener noreferrer">${esc(c.title)}</a></h2>${personalStatus}</div>${meta.length?`<div class="meta">${meta.join('')}</div>`:''}${actions}</article>`;
  }).join('');
  empty.hidden=list.length!==0;
  grid.querySelectorAll('[data-chapter]').forEach(button=>button.addEventListener('click',()=>completeChapter(button)));
}
async function completeChapter(button,rating){
  if(!await requireAuthenticated('记录本章学习进度'))return;
  if(rating===undefined){
    const host=button.parentNode;
    if(!host)return;
    const picker=document.createElement('div');picker.className='review-rating-picker';picker.setAttribute('role','group');picker.setAttribute('aria-label','本次复习记忆情况');
    const prompt=document.createElement('span');prompt.textContent='回忆得怎样？';picker.appendChild(prompt);
    [['1','忘了'],['2','有点困难'],['3','记得'],['4','很轻松']].forEach(([grade,label])=>{
      const choice=document.createElement('button');choice.type='button';choice.textContent=label;choice.dataset.rating=grade;
      choice.addEventListener('click',()=>{picker.remove();button.hidden=false;completeChapter(button,Number(grade))});picker.appendChild(choice)
    });
    button.hidden=true;host.appendChild(picker);return
  }
  const chapter=chapters.find(item=>item.id===button.dataset.chapter);
  if(!chapter){button.disabled=false;return}
  const previousInfo=state.data.contents[chapter.id]?{...state.data.contents[chapter.id]}:null;
  const previousDue=state.due.items[chapter.id]||null;
  const currentRounds=Number(previousInfo&&previousInfo.rounds||0);
  state.data.contents[chapter.id]={...(previousInfo||{}),rounds:currentRounds+1,last_activity_at:new Date().toISOString()};
  delete state.due.items[chapter.id];
  updateStats();renderDue();renderCards();
  button.disabled=true;button.textContent='记录中…';toast.textContent='正在保存学习记录…';
  try{
    const isProblem=Boolean(chapter.problem_id);
    const payload=isProblem?{problem_id:Number(chapter.problem_id),rating}:{module_id:moduleId,content_id:chapter.id,rating};
    const response=await guestAuth.request(isProblem?'/api/complete':'/api/content/complete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)},'记录本章学习进度');
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||'记录失败');
    const ratingName={again:'忘了',hard:'有点困难',good:'记得',easy:'很轻松'}[result.rating_name]||{1:'忘了',2:'有点困难',3:'记得',4:'很轻松'}[rating];
    toast.textContent=result.already_reviewed_today
      ?`今天已记录过「${chapter.title}」评分，沿用「${ratingName}」（${result.interval_days} 天后复习）`
      :`已记录「${chapter.title}」第 ${result.round_no} 轮（${ratingName}，${result.interval_days} 天后复习）`;
    await refresh();
  }catch(error){
    if(previousInfo)state.data.contents[chapter.id]=previousInfo;else delete state.data.contents[chapter.id];
    if(previousDue)state.due.items[chapter.id]=previousDue;
    updateStats();renderDue();renderCards();
    toast.textContent=`记录失败：${error.message}`;button.disabled=false;button.textContent='完成一轮'
  }
}
async function refresh(){
  if(authStatus!=='authenticated'){
    paintAuthState(guestAuth.getState());
    return;
  }
  try{
    const [libraryResponse,dailyResponse]=await Promise.all([
      guestAuth.request('/api/library',{cache:'no-store'},'查看学习进度'),
      guestAuth.request(`/api/daily?module=${encodeURIComponent(moduleId)}`,{cache:'no-store'},'查看复习计划')
    ]);
    if(!libraryResponse.ok||!dailyResponse.ok)throw new Error('database unavailable');
    state.data=await libraryResponse.json();
    const daily=await dailyResponse.json();
    state.due.today=daily.today;
    state.due.items={};
    daily.contents.forEach(item=>{state.due.items[item.content_id]=item.due_date});
    state.online=true;
    connection.classList.add('online');connection.textContent='学习服务已连接';serverNotice.hidden=true;
  }catch(error){
    if(error&&error.category==='unauthorized'){
      paintAuthState(guestAuth.getState());
      return;
    }
    state.online=false;
    state.due.today='';state.due.items={};
    connection.classList.remove('online');connection.textContent='暂时无法连接学习服务';serverNotice.hidden=false;
  }
  updateStats();renderDue();renderCards();
}
search.addEventListener('input',renderCards);
[topic,status,difficulty].filter(Boolean).forEach(control=>control.addEventListener('change',renderCards));
if(serverRetry)serverRetry.addEventListener('click',refresh);
let moduleSessionKey='';
function activateModuleSession(session){
  if(!session||session.status==='checking')return;
  paintAuthState(session);
  if(session.status!=='authenticated'){moduleSessionKey='';return}
  const key=String(session.user&&(session.user.id||session.user.username)||'authenticated');
  if(moduleSessionKey===key)return;
  moduleSessionKey=key;
  refresh();
}
document.addEventListener('interviewforge:auth-change',event=>{
  if(event&&event.detail&&event.detail.status!=='checking')activateModuleSession(event.detail);
});
renderCards();
guestAuth.ready().then(activateModuleSession).catch(()=>paintAuthState({status:'error',reason:'session_check_failed'}));
</script>"""


# ---------------------------------------------------------------------------
# 模块首页生成(数据流第 5 步的模块页半边)：
# 组成——统计徽标(章节数/已完成/累计轮次)、人工或自动简介、进度条、
# “本模块待复习”区块、搜索框/专题下拉/轮次下拉，以及章节卡片网格。
# 安全细节：chapters/topics 用 json.dumps 序列化后再把 "</" 替换成 "<\/"，
# 防止章节标题里含 “</script>” 时提前闭合页面脚本标签(JSON 注入防护)。
# 与 study_server 的契约：页面里的 JS(MODULE_PAGE_JS)靠 /api/library、/api/daily
# 填充完成数/轮次/到期，本函数只负责注入静态章节数据。
# ---------------------------------------------------------------------------
def module_index_page(module: dict[str, object], page_chapters: list[dict[str, object]], *, after_hero: str = "") -> str:
    """生成与 Interview Forge同风格的模块首页：统计、简介、进度、筛选与卡片。"""
    module_id = str(module["id"])
    unit = str(module.get("unit", "章"))
    count = len(page_chapters)
    # topics 用 dict.fromkeys 去重并保插入序(专题下拉选项顺序与源笔记顺序一致)；
    # 章节数据与专题数据分别序列化，喂给 MODULE_PAGE_JS 的两个 JSON 占位符。
    topics = list(dict.fromkeys(str(c.get("category")) for c in page_chapters if c.get("category")))
    chapters_json = json.dumps(page_chapters, ensure_ascii=False).replace("</", "<\\/")
    topics_json = json.dumps(topics, ensure_ascii=False).replace("</", "<\\/")
    script = (
        MODULE_PAGE_JS
        .replace("__MODULE_ID__", module_id)
        .replace("__UNIT__", unit)
        .replace("__CHAPTERS_JSON__", chapters_json)
        .replace("__TOPICS_JSON__", topics_json)
    )
    difficulty_filter = ""
    if any(c.get("difficulty") for c in page_chapters):
        difficulty_filter = ('<div class="field"><label for="difficulty">难度</label><select id="difficulty">'
                             '<option value="">全部难度</option><option>简单</option><option>中等</option>'
                             '<option>困难</option></select></div>')
    about = html.escape(str(module.get("about") or ""))
    if module_id in transformer_labs.COURSES:
        about = html.escape(transformer_labs.COURSES[module_id][1])
    # 简介来源优先级：登记表人工文案 > module_about 自动提取 > 兜底文案
    # (后者在 build() 组装模块 dict 时决定)；HTML 转义后放入模块页，防注入。
    return f'''<div class="shell">{topbar("..", "学习书架")}
<header class="module-hero">
  <div>
    <h1>{html.escape(str(module['title']))}</h1>
    <div class="module-sub">{html.escape(str(module['category']))} · {count} {unit} · 支持多轮学习记录</div>
    <div class="module-about">{about}</div>
    <div id="connection" class="connection">正在确认账号状态</div>
  </div>
  <div class="module-stats">
    <div class="stat"><span>{unit}数</span><strong>{count}</strong></div>
    <div class="stat auth-private"><span>已完成</span><strong id="completedCount">0</strong></div>
    <div class="stat auth-private"><span>累计轮次</span><strong id="totalRounds">0</strong></div>
  </div>
</header>{after_hero}
<section class="guest-mode" id="guestMode" hidden aria-live="polite"><div><strong id="guestModeTitle">游客模式</strong><p id="guestModeCopy">本章节及所有公开题解均可直接阅读；登录后可记录轮次、收藏、安排复习并使用 AI。</p></div><div class="guest-mode-actions"><a id="guestLoginLink" href="../../pages/login.html">登录</a><a class="primary" id="guestRegisterLink" href="../../pages/register.html">注册</a></div></section>
<div id="serverNotice" class="notice" hidden>暂时无法连接学习服务，当前仅可浏览内容；恢复连接后才能记录学习进度。<button id="serverRetry" type="button">重试</button></div>
<section class="module-progress auth-private" aria-labelledby="progressLabel"><div class="progress-head"><span id="progressLabel">至少完成一轮的{unit}</span><strong id="progressText">0 / {count}</strong></div><div id="progressBar" class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="{count}" aria-valuenow="0"><div id="progress"></div></div></section>
<section id="moduleDue" class="module-due auth-private" aria-labelledby="moduleDueTitle"><div class="due-head"><h2 id="moduleDueTitle">本模块待复习</h2><span id="moduleDueSummary" class="due-summary">正在读取…</span></div><div id="moduleDueList" class="due-list"></div></section>
<section class="module-controls" aria-label="筛选章节">
  <div class="field"><label for="search">搜索</label><input id="search" type="search" placeholder="标题、方法或简介" autocomplete="off"></div>
  <div class="field" id="topicWrap"><label for="topic">专题</label><select id="topic"><option value="">全部专题</option></select></div>
  {difficulty_filter}<div class="field auth-private"><label for="status">学习轮次</label><select id="status"><option value="">全部轮次</option><option value="due">待复习</option><option value="new">尚未完成</option><option value="once">完成 1 轮</option><option value="repeat">完成 2 轮以上</option></select></div>
</section>
<section class="chapter-grid" id="chapterGrid"></section>
<div id="empty" class="empty" hidden>没有匹配的内容，请调整搜索词或筛选条件。</div>
<div id="toast" class="toast" aria-live="polite"></div></div>
{script}'''


# ---------------------------------------------------------------------------
# Hot 100 模块(modules 列表的第 0 个)：不拆 Markdown，而是把 build_hot100 的
# 题目目录原样登记成书架章节——每道题 = 一章，章节页直接复用 build_hot100
# 生成的题解 HTML(URL 指向 ../03-题解/<folder>/<04d题号-题名>.html)，
# 书架与 Interview Forge因此共享同一套题解页面，互不重复渲染。
# 数据流/关系：
#   - PROBLEMS 是本文件从 build_hot100 import 的模块级解析结果(构建期快照)，
#     所以必须保证 build_hot100 先完成(其 build() 末尾 subprocess 调本文件)；
#   - content_id 统一为 "hot100:NNNN"(题号补 4 位)，与课程章节 "模块id:NN"
#     格式一致，study_server 写 content_events 时无需区分来源；
#   - routes 把 /03-题解/<folder>/<file> 的真实 URL 映射到该模块——服务器按
#     请求路径反查 module/content，再记录“完成一轮”事件；
#   - 本模块的 index.html 是 meta refresh 跳转页(0 秒跳回 ../../index.html，
#     即 Interview Forge首页)，点击卡片/记录完成都在 Hot 100 站内进行。
# ---------------------------------------------------------------------------
def build_hot100_module() -> tuple[dict[str, object], dict[str, dict[str, str]]]:
    """把 Hot 100 题目目录生成为书架模块，首页直接迁移到 Interview Forge。"""
    module_dir = OUTPUT_ROOT / "hot100"
    module_dir.mkdir(parents=True, exist_ok=True)
    chapters: list[dict[str, object]] = []
    routes: dict[str, dict[str, str]] = {}
    for problem in PROBLEMS:
        content_id = f"hot100:{int(problem['id']):04d}"
        filename = f"{int(problem['id']):04d}-{safe_name(str(problem['title']))}.html"
        chapter_url = f"../books/hot100/03-题解/{problem['folder']}/{filename}"
        chapters.append({
            "id": content_id,
            "title": f"{int(problem['id']):04d} {problem['title']}",
            "url": chapter_url,
            "difficulty": problem["difficulty"],
            "method": problem["method"],
        })
        routes[f"/books/hot100/03-题解/{problem['folder']}/{filename}"] = {"module_id": "hot100", "content_id": content_id}
    topics = sorted({p["category"] for p in PROBLEMS})
    module = {
        **HOT100_MODULE,
        "chapter_count": len(chapters),
        "chapters": chapters,
        "url": "../index.html",
        "about": f"{len(chapters)} 道高频算法题，覆盖 {len(topics)} 个专题；点击卡片直接进入对应题解，完成一轮会同步到书架进度。",
    }
    redirect_page = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta http-equiv="refresh" content="0; url=../../index.html"><title>{html.escape(module['title'])} · InterviewForge</title><link rel="stylesheet" href="../assets/library.css?v={LIBRARY_STYLE_VERSION}"></head><body><div class="shell" style="min-height:70vh;display:grid;place-items:center"><main class="chapter-list" style="text-align:center"><h1>{html.escape(module['title'])}</h1><p>正在打开 Interview Forge…</p><p><a href="../../index.html">如果未自动跳转，请点击这里</a></p></main></div></body></html>'''
    (module_dir / "index.html").write_text(mark_cross_page_links(redirect_page), encoding="utf-8")
    return module, routes


# ---------------------------------------------------------------------------
# 搜索索引文本清洗：把章节正文压成一行可检索纯文本——剥掉代码围栏(含内部内容，
# 代码不算可读正文)、标题符号、图片/链接语法、强调符号，然后整段截断到约
# limit=1400 字符，控制 search-index.json 的体积与检索量。
# 与 clean_summary_line 的差异：这里保留正文只去结构(“全文”)，那里提炼一句话
# (“摘要”)；前者喂 search-index.json，后者喂模块页卡片 intro。
# ---------------------------------------------------------------------------
def clean_search_text(body: str, limit: int = 1400) -> str:
    """把章节正文清洗成可检索的纯文本（去掉代码围栏、标题符号、Markdown 链接）。"""
    lines: list[str] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        cleaned = re.sub(r"^#{1,6}\s+", "", line)
        cleaned = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", cleaned)
        cleaned = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cleaned)
        cleaned = re.sub(r"[`*_>|]", " ", cleaned)
        if cleaned.strip():
            lines.append(cleaned.strip())
    return " ".join(lines)[:limit]


def public_question_entries() -> list[dict[str, object]]:
    """Index the public banks whose question pages are rendered outside the library."""
    entries: list[dict[str, object]] = []
    banks = (
        ("huawei-od", "华为 OD 机试题库", "*/*.md"),
        ("company-solutions", "企业高频题解", "*/*.md"),
        ("company-oj", "企业机考真题", "*/*.md"),
        ("ai-exam", "AI 岗机试真题库", "*/*/*.md"),
    )
    for bank, label, pattern in banks:
        source = NOTES_ROOT / bank
        for md in sorted(source.glob(pattern)):
            rel = md.relative_to(source)
            if rel.parts[0].startswith("_") or not md.with_suffix(".html").is_file():
                continue
            text = md.read_text(encoding="utf-8-sig")
            heading = re.search(r"(?m)^#\s+(.+?)\s*$", text)
            title = heading.group(1).strip() if heading else md.stem
            entries.append({
                "id": ":".join((bank, *rel.with_suffix("").parts)),
                "kind": "question",
                "module_id": bank,
                "module_title": label,
                "title": title,
                "url": f"../books/{bank}/{rel.with_suffix('.html').as_posix()}",
                "text": clean_search_text(f"{md.parent.name}\n{text}"),
            })
    return entries


# ---------------------------------------------------------------------------
# 全文搜索页(search.html)：
#   - 构建期：生成 search-index.json(全部章节的 id/标题/模块名/清洗后正文，
#     见 build() 末尾)，随书架一起落盘；
#   - 运行期（服务端优先）：优先调 study_server 的 /api/search（索引常驻服务端
#     内存，公网搜索免下载 1.5MB 索引文件），标题 3 分/模块名 2 分/正文 1 分，
#     降序取前 60；服务端不可用时自动回退为“fetch 静态索引 + 客户端打分”的
#     离线模式（双击打开静态文件也能搜索）；
#   - 索引加载失败的提示引导用户经“启动学习站.cmd”访问(HTTP 服务才提供
#     search-index.json 的 MIME 与缓存策略)。
# 架构含义：搜索 = 服务端在线搜索为主 + 构建期离线索引为兜底。
# ---------------------------------------------------------------------------
def search_page(chapter_count: int) -> str:
    body = '''<div class="shell">__TOPBAR__
<section class="hero"><h1>全文搜索</h1><p>跨全部书架模块（__CHAPTER_COUNT__ 个章节）搜索标题与正文，返回最多 60 条带摘要的结果，适合深度检索。</p><p class="search-note">只想快速定位某个课程或章节？<a href="index.html">回学习书架</a>用顶部搜索框，边搜边收窄范围更快。</p><p style="margin-top:6px"><span class="search-kbd">Ctrl</span> / <span class="search-kbd">⌘</span> + <span class="search-kbd">K</span> 快速聚焦搜索框</p></section>
<div class="module-controls"><div class="field"><label for="searchInput">关键词</label><input id="searchInput" type="search" placeholder="输入关键词，如 循环依赖、MVCC、线程池、Kafka" autocomplete="off"></div></div>
<p id="searchSummary" class="muted" role="status" aria-live="polite">输入关键词开始搜索。</p>
<main id="results" class="chapter-grid" aria-live="polite"></main>
</div>
<script>
let entries=[],ready=false,serverMode=true;
let searchTimer=null,queryVersion=0,searchController=null;
const input=document.getElementById('searchInput');
const results=document.getElementById('results');
const searchSummary=document.getElementById('searchSummary');
function escHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function hl(text,q){const i=text.toLowerCase().indexOf(q.toLowerCase());if(i<0)return escHtml(text);
return escHtml(text.slice(0,i))+'<mark>'+escHtml(text.slice(i,i+q.length))+'</mark>'+escHtml(text.slice(i+q.length))}
document.addEventListener('keydown',e=>{
if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();input.focus();input.select()}
if(e.key==='/'&&document.activeElement!==input&&!e.metaKey&&!e.ctrlKey){e.preventDefault();input.focus()}});
function esc(value){return String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))}
function score(entry,q){
  const title=entry.title.toLowerCase(),mod=entry.module_title.toLowerCase(),text=(entry.text||'').toLowerCase();
  if(title.includes(q))return 3;
  if(mod.includes(q))return 2;
  return text.includes(q)?1:0;
}
function card(e){return `<article class="chapter-card"><div class="card-head"><h2><a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.title)}</a></h2></div><div class="meta"><span class="pill">${esc(e.module_title)}</span></div></article>`}
function renderHint(text){results.innerHTML='<p class="empty">'+text+'</p>'}
function renderSearchSummary(count,truncated){
  const total=Math.max(0,Number(count)||0);
  searchSummary.textContent=total?`共 ${total} 个章节匹配${truncated?'，当前显示前 60 条':''}`:'没有找到匹配章节，试试更短的关键词或其他说法。';
}
function renderLocal(){
  const q=input.value.trim().toLowerCase();
  if(!q){results.innerHTML='<p class="empty">输入关键词开始搜索。</p>';searchSummary.textContent='输入关键词开始搜索。';return}
  const matches=entries.map(e=>({e,s:score(e,q)})).filter(x=>x.s>0).sort((a,b)=>b.s-a.s);
  const hits=matches.slice(0,60);
  renderSearchSummary(matches.length,matches.length>hits.length);
  if(!hits.length){results.innerHTML='<p class="empty">没有找到匹配章节，试试更短的关键词或其他说法。</p>';return}
  const groups={};
  hits.forEach(({e})=>{const m=e.module_title||'其他';(groups[m]=groups[m]||[]).push(e)});
  results.innerHTML=Object.keys(groups).map(m=>
    '<div class="search-group"><div class="search-group-title">'+escHtml(m)+' · '+groups[m].length+'</div>'+
    groups[m].map(e=>cardHl(e,q)).join('')+'</div>').join('');
}
function cardHl(e,q){
  const text=String(e.snippet||e.text||'').replace(/\\s+/g,' ').trim();
  const lower=text.toLowerCase(),at=lower.indexOf(q.toLowerCase());
  const excerpt=at<0?'':(at>0?'…':'')+hl(text.slice(Math.max(0,at-46),Math.min(text.length,at+q.length+66)),q)+(at+q.length+66<text.length?'…':'');
  return '<article class="chapter-card"><div class="card-head"><h2><a href="'+escHtml(e.url)+'" target="_blank" rel="noopener noreferrer">'+hl(e.title,q)+'</a></h2></div><div class="meta"><span class="pill">'+escHtml(e.module_title)+'</span></div>'+(excerpt?'<p class="search-snippet">'+excerpt+'</p>':'')+'</article>';
}
async function searchServer(q,version){
  searchSummary.textContent='正在搜索…';
  renderHint('搜索中…');
  if(searchController)searchController.abort();
  const controller=new AbortController();
  searchController=controller;
  const timeout=setTimeout(()=>controller.abort(),12000);
  try{
    const r=await fetch('/api/search?q='+encodeURIComponent(q),{cache:'no-store',signal:controller.signal});
    if(!r.ok)throw new Error('server');
    const d=await r.json();
    if(version!==queryVersion)return;
    const items=Array.isArray(d.items)?d.items:[];
    const count=Number.isFinite(Number(d.count))?Number(d.count):items.length;
    renderSearchSummary(count,Boolean(d.has_more)||count>items.length);
    if(!items.length){results.innerHTML='<p class="empty">没有找到匹配章节，试试更短的关键词或其他说法。</p>';return}
    const groups={};
    items.forEach(e=>{const m=e.module_title||'其他';(groups[m]=groups[m]||[]).push(e)});
    results.innerHTML=Object.keys(groups).map(m=>
      '<div class="search-group"><div class="search-group-title">'+escHtml(m)+' · '+groups[m].length+'</div>'+
      groups[m].map(e=>cardHl(e,q)).join('')+'</div>').join('');
  }catch(e){
    if(e.name==='AbortError'||version!==queryVersion)return;
    serverMode=false;                       // 服务端不可用 → 回退静态索引模式
    try{await loadIndex();if(version===queryVersion)renderLocal()}catch(err){if(version===queryVersion)renderHint('索引加载失败，请稍后重试。')}
  }finally{clearTimeout(timeout)}
}
async function loadIndex(){
  if(ready)return;
  renderHint('索引加载中…（首次较慢，加载后走浏览器缓存）');
  const r=await fetch('search-index.json');
  if(!r.ok)throw new Error('index');
  entries=await r.json();ready=true;
}
input.addEventListener('input',()=>{
  const q=input.value.trim();
  queryVersion+=1;
  const version=queryVersion;
  // 搜索词写回 URL：same-tab 跳到章节后“返回”不丢关键词与结果
  // （HTML no-store 禁用 bfcache，不写回就真的丢了）。file:// 下可能抛错，静默降级。
  try{history.replaceState(null,'',q?('?q='+encodeURIComponent(q)):location.pathname)}catch(_){}
  if(searchTimer)clearTimeout(searchTimer);
  if(searchController)searchController.abort();
  if(!q){renderHint('输入关键词开始搜索。');return}
  if(serverMode){searchTimer=setTimeout(()=>searchServer(q,version),200)}else{searchTimer=setTimeout(()=>loadIndex().then(()=>{if(version===queryVersion)renderLocal()}).catch(()=>{if(version===queryVersion)renderHint('索引加载失败，请稍后重试。')}),200)}
});
// URL 携带 ?q= 时（如从书架/搜索入口跳转）自动执行一次搜索
const initialQ=new URLSearchParams(location.search).get('q')||'';
if(initialQ.trim()){input.value=initialQ;input.dispatchEvent(new Event('input'))}
document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('.chapter-card a'):null;if(!a)return;var q=input.value.trim();if(!q)return;try{var u=new URL(a.href,location.href);u.searchParams.set('q',q);a.href=u.href;}catch(_){}} ,true);
</script>'''
    body = body.replace("__TOPBAR__", topbar(".", "全文搜索")).replace("__CHAPTER_COUNT__", str(chapter_count))
    return document("全文搜索 · InterviewForge", body, "assets/library.css")


def _replace_required(source: str, old: str, new: str, label: str) -> str:
    """Apply one ordered template transform and fail loudly if its anchor moved."""
    if old not in source:
        raise RuntimeError(f"{label}模板锚点缺失：{old[:72]}")
    return source.replace(old, new, 1)


# ---------------------------------------------------------------------------
# 主流程 build()：资产准备 → Hot 100 模块登记 → 逐模块“拆章 → 逐章渲染 →
# 模块页落盘” → manifest / 搜索索引 / 总页落盘。
# 触发方式：直接运行本文件，或被 build_hot100.build() 末尾的 subprocess 调用
# (build_hot100.py 1242-1244 行)；两处共用同一入口保证产物一致。
# ---------------------------------------------------------------------------
def private_shelf_entry(body: str) -> str:
    """Empty mount only: metadata must come from the authenticated status API."""
    anchor = '<main class="module-grid" id="moduleGrid">'
    return _replace_required(body, anchor,
        '<section id="privateTeachingShelf" class="module-grid" hidden style="display:none;margin-bottom:18px"></section>'
        '<script src="../assets/private-archive-entry.js?v=12" defer></script>' + anchor,
        'private shelf mount')


def shelf_reading_entry(body: str) -> str:
    anchor = '<section id="shelfDueSummary"'
    body = _replace_required(body, anchor, '''<section id="shelfResume" class="shelf-resume auth-private" data-phone-before="shelfBookHeading" hidden aria-labelledby="resumeHeading">
      <div><h2 id="resumeHeading">继续阅读</h2><a data-resume-book></a><span aria-hidden="true"> / </span><span data-resume-chapter></span></div>
      <a class="resume-open" data-resume-open>继续本章 →</a></section>''' + anchor, "resume mount")
    # The shared script updates progress and reading position from the same
    # authenticated request, including after the reader switches tabs.
    start = body.index("guestAuth.request('/api/library'")
    end = body.index("fetch('/api/favorites'", start)
    body = body[:start] + body[end:]
    return body + '<script src="../assets/shelf-reading.js?v=1"></script>'


def prepare_library_assets() -> None:
    # 第 0 步：固定资产落盘。library.css / library-mermaid.js 只 strip 首尾空白再写
    # (与常量内容逐字节一致，便于 check 脚本比对)；版本号 ?v= 在页面引用处统一。
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    # 术语词典导出：以 interview_forge/data/glossary.py 为唯一权威源，
    # 每次构建重新生成 assets/glossary.json，保证前端词条与服务端一致。
    try:
        from interview_forge.data.glossary import GLOSSARY, glossary_map
        (HOT100_ROOT / "assets" / "glossary.json").write_text(
            json.dumps({"entries": GLOSSARY, "index": glossary_map()}, ensure_ascii=False, indent=1, sort_keys=True),
            encoding="utf-8",
        )
    except ImportError:
        pass
    (OUTPUT_ROOT / "assets").mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "assets" / "library.css").write_text(LIBRARY_CSS.strip() + "\n", encoding="utf-8")
    (OUTPUT_ROOT / "assets" / "library-mermaid.js").write_text(MERMAID_JS.strip() + "\n", encoding="utf-8")
    # 术语注释 assets：词典(glossary.json) + 引擎(js) + 样式(css) 一并复制到
    # library/assets/，供章节页以 ../assets/ 相对路径直接引用。
    for asset_name in ("ai-launcher.css", "ai-page-context.js", "ai-launcher.js",
                       "term-tooltip.css", "term-tooltip.js", "glossary.json",
                       "engagement-tracker.js"):
        shutil.copy2(HOT100_ROOT / "assets" / asset_name, OUTPUT_ROOT / "assets" / asset_name)
    # 【沉浸脚本下线说明】早期版本曾在 assets 里输出 immersive.js(沉浸阅读增强)，
    # 学习记录/沉浸交互已内联进各章节页的 <script>(见下方 reader 模板)，
    # 这里把历史遗留的旧文件删掉，避免 assets 残留无用脚本被检查脚本误报。
    old_immersive = OUTPUT_ROOT / "assets" / "immersive.js"
    if old_immersive.exists():
        old_immersive.unlink()
    # Mermaid 运行库从 tools/vendor 原样拷入 assets(体积大且无需构建处理，
    # 只做版本固定的复制)；源文件缺失直接抛错——构建失败比线上页面静默坏掉
    # 更好定位。
    mermaid_source = HOT100_ROOT / "tools" / "vendor" / "mermaid-11.16.1.min.js"
    mermaid_vendor = OUTPUT_ROOT / "assets" / "mermaid-11.16.1.min.js"
    if not mermaid_source.exists():
        raise FileNotFoundError(f"缺少 Mermaid 源运行库：{mermaid_source}")
    shutil.copy2(mermaid_source, mermaid_vendor)


def _write_shelf_file(name: str, text: str) -> None:
    """Publish complete shelf files even when a reader still has the old file open."""
    target = OUTPUT_ROOT / name
    temporary = target.with_suffix(f"{target.suffix}.{os.getpid()}.building")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def build(hot200_only: bool = False, *, book_ids: set[str] | None = None) -> None:
    """Rebuild the shelf, optionally replacing only selected books in an existing release."""
    if hot200_only:
        if book_ids is not None:
            raise ValueError("Choose either --hot200-only or --book")
        book_ids = {build_hot200_extra.MODULE_ID}
    if book_ids is not None:
        known = {"hot100"} | {item["id"] for item in LIBRARY_MODULES}
        if not book_ids or book_ids - known:
            raise ValueError(f"Invalid library selection: {book_ids - known}")
    # 增量构建缓存：脚本自身哈希或资源版本变化时整体失效（详见 build_cache）。
    cache = build_cache.load_cache(HOT100_ROOT)
    cache = build_cache.invalidate_on_tool_change(cache, Path(__file__).resolve())
    if book_ids is not None:
        # Preserve unrelated release content, including independently generated banks.
        manifest = json.loads((OUTPUT_ROOT / "manifest.json").read_text(encoding="utf-8"))
        old_index = json.loads((OUTPUT_ROOT / "search-index.json").read_text(encoding="utf-8"))
        modules = [m for m in manifest["modules"] if m["id"] not in book_ids]
        routes = {url: target for url, target in manifest["routes"].items()
                  if target["module_id"] not in book_ids}
        search_entries = [e for e in old_index if e["module_id"] not in book_ids]
    else:
        prepare_library_assets()
        modules, routes, search_entries = [], {}, []
    if book_ids is None or "hot100" in book_ids:
        # 模块列表以 Hot 100 模块打头(数据流第 1 步的“登记”对它是程序生成)：
        # 它没有源笔记，url 直接指向 Interview Forge首页；routes 先并入它的题目映射。
        hot100_module, hot100_routes = build_hot100_module()
        modules.append(hot100_module)
        routes.update(hot100_routes)
        # Hot 100 章节的搜索条目：题解页由 build_hot100 维护，这里没有可清洗的正文，
        # 索引用 方法(method) + 难度(difficulty) 作为检索字段——搜“滑动窗口”能命中
        # 对应题解，再经 module_title / url 跳转到题解页。
        search_entries.extend([
            {
                "id": str(chapter["id"]),
                "module_id": "hot100",
                "kind": "question",
                "module_title": "Hot 100 算法刷题精讲",
                "title": str(chapter["title"]),
                "url": str(chapter["url"]),
                "text": f"{chapter.get('method', '')} {chapter.get('difficulty', '')}",
            }
            for chapter in hot100_module["chapters"]
        ])
    expected_chapter_pages: set[Path] = set()
    # source_modules：把登记表里的相对路径源笔记解析成“绝对路径 → 模块 id”映射，
    # rewrite_local_links 靠它把“指向其他课程 .md 的链接”改写为对应模块首页。
    source_modules = {(NOTES_ROOT / definition["source"]).resolve(): str(definition["id"]) for definition in LIBRARY_MODULES}
    # 逐个课程模块：读源(utf-8-sig 兼容带 BOM 的源文件)→ 拆章 → 建模块目录。
    for definition in LIBRARY_MODULES:
        if book_ids is not None and definition["id"] not in book_ids:
            continue
        if definition["id"] == "ai-handwriting":
            from scripts.build import build_handwriting
            module, paths, entries = build_handwriting.build(NOTES_ROOT, OUTPUT_ROOT, definition)
            modules.append(module)
            routes.update(paths)
            search_entries.extend(entries)
            expected_chapter_pages.update(OUTPUT_ROOT / ch["url"] for ch in module["chapters"])
            continue
        source = NOTES_ROOT / definition["source"]
        text = source.read_text(encoding="utf-8-sig")
        # split_chapters 返回 (书名, 章节列表)；模块显示名优先用登记表 title，
        # 源里的一级标题只作登记表为空时的兜底(见下方模块 dict 组装处)。
        is_hot200 = definition["id"] == build_hot200_extra.MODULE_ID
        if is_hot200:
            raw_chapters, src_sha, updated_at = build_hot200_extra.load_chapters(
                HOT100_ROOT, (p["id"] for p in PROBLEMS)
            )
            book_title = definition["title"]
        else:
            book_title, raw_chapters = split_chapters(text, definition["title"])
            src_sha = build_cache.file_sha256(source)
            updated_at = source.stat().st_mtime
        labs = []
        book_id = definition["id"]
        if book_id in transformer_labs.COURSES:
            labs = transformer_labs.catalog(raw_chapters, book_id)
            lab_assets = transformer_labs.fingerprint(book_id)
            src_sha = hashlib.sha256((src_sha + lab_assets).encode()).hexdigest()
        # 章节页展示的“最后更新”：取源笔记文件的修改时间（内容真实变更时才前进）
        book_updated = datetime.fromtimestamp(updated_at).strftime("%Y-%m-%d")
        module_dir = OUTPUT_ROOT / definition["id"]
        assets_dir = module_dir / "assets"
        module_dir.mkdir(parents=True, exist_ok=True)
        if is_hot200:
            shutil.copy2(source.parent / "LICENSE-walkccc.txt", module_dir / "LICENSE-walkccc.txt")
        # chapters 是“书架侧”章节数据(id/标题/链接/intro)，后续喂给模块页 JS 与
        # manifest；章节页文件名统一 chapter-NN.html，章节 id 统一 “模块id:NN”。
        chapters: list[dict[str, object]] = []
        # 增量构建：整本书源哈希未变且该书全部章节输出都在 → 跳过章节正文渲染
        # （元数据、搜索索引仍照常收集）；需要渲染时该书所有章节并行渲染。
        rel_source = source.relative_to(HOT100_ROOT).as_posix()
        book_outputs = [
            f"library/{definition['id']}/chapter-{index:02d}.html"
            for index in range(1, len(raw_chapters) + 1)
        ]
        if is_hot200:
            book_outputs.extend(f"library/{definition['id']}/demos/{c['number']}.html" for c in raw_chapters)
        expected_chapter_pages.update(module_dir / f"chapter-{index:02d}.html" for index in range(1, len(raw_chapters) + 1))
        need_render = build_cache.needs_rebuild(cache, "book:" + rel_source, src_sha, book_outputs, HOT100_ROOT)
        prepared_map: dict[str, str] = {}
        for index, raw_chapter in enumerate(raw_chapters, 1):
            chapter_id = raw_chapter.get("content_id") or f"{definition['id']}:{index:02d}"
            # 章节正文流水线：净化+互链改写 → Markdown 渲染 → 演示内嵌 → 拼章节页模板。
            body = raw_chapter["body"]
            if not is_hot200:
                body = rewrite_local_links(body, source, assets_dir, source_modules)
            prepared_map[chapter_id] = normalize_chapter_markdown(body)
            if labs:
                # Keep the invisible placement marks out of summaries and search results.
                raw_chapter["body"] = transformer_labs.MARKER.sub("", raw_chapter["body"])
        contents_map: dict[str, str] = {}
        if need_render and prepared_map and not is_hot200:
            jobs = list(prepared_map.items())
            try:
                with ProcessPoolExecutor(max_workers=PARALLEL_WORKERS) as pool:
                    rendered = pool.map(_render_chapter_body_worker, jobs)
                    for chapter_id, content in rendered:
                        contents_map[chapter_id] = content
            except PermissionError:
                # Some restricted Windows runners deny creating multiprocessing pipes;
                # retain deterministic correctness with a sequential fallback.
                for chapter_id, content in map(_render_chapter_body_worker, jobs):
                    contents_map[chapter_id] = content
            build_cache.mark_built(cache, "book:" + rel_source, src_sha, book_outputs)
        for index, raw_chapter in enumerate(raw_chapters, 1):
            chapter_id = raw_chapter.get("content_id") or f"{definition['id']}:{index:02d}"
            filename = f"chapter-{index:02d}.html"
            # 章节元数据进模块 chapters：id/标题/相对链接/intro(章节摘要)，
            # 供模块首页 JS 渲染卡片、筛选与搜索（不依赖章节正文渲染结果）。
            route = f"/library/{definition['id']}/{filename}"
            routes[route] = {"module_id": definition["id"], "content_id": chapter_id}
            chapters.append({
                "id": chapter_id,
                "title": raw_chapter["title"],
                "url": f"{definition['id']}/{filename}",
                "intro": chapter_summary(raw_chapter["body"]),
                **{k: raw_chapter[k] for k in ("category", "difficulty") if k in raw_chapter},
            })
            search_entries.append({
                "id": chapter_id,
                "module_id": definition["id"],
                "module_title": definition["title"] or book_title,
                "title": raw_chapter["title"],
                "url": f"{definition['id']}/{filename}",
                "text": clean_search_text(raw_chapter["body"] if not is_hot200 else
                                          f'{raw_chapter["category"]} {raw_chapter["difficulty"]}\n{raw_chapter["body"]}'),
                **({"kind": "question"} if is_hot200 else {}),
            })
            if is_hot200:
                if need_render:
                    build_hot200_extra.render_problem(HOT100_ROOT, module_dir, raw_chapters, index - 1)
                continue
            content = contents_map.get(chapter_id)
            if content is None:
                continue  # 增量跳过：该章输出已存在且源未变
            lab_head = ""
            if labs:
                content, lab_head = transformer_labs.chapter(content, book_id)
                lab_head = lab_head or transformer_labs.assets([])
                if book_id in transformer_labs.FOUNDATIONS and 'class="mermaid-diagram"' in content:
                    lab_head += transformer_labs.asset_tag("foundation-diagrams.js")
            chapter_style_version = (
                LIBRARY_DIAGRAM_STYLE_VERSION
                if 'class="mermaid-diagram"' in content
                else LIBRARY_STYLE_VERSION
            )
            # —— 以下为渲染+拼装+落盘（仅 need_render 的章节执行）——
            # 【演示内嵌机制 <!--demo:文件名-->】章节源里出现该 HTML 注释占位时，
            # 把它替换为 <iframe src="../../05-可视化/<文件名>?embed=1">：
            # 交互演示页(由 build_html_site 生成)以嵌入模式套进章节正文，
            # 读者在阅读页里原地运行演示；iframe title 取文件名去掉扩展名的
            # stem，loading="lazy" 懒加载避免页面首屏被多个演示拖慢。
            content = re.sub(
                r"<!--demo:([^>]+?)-->",
                lambda match: (
                    '<div class="demo-embed">'
                    f'<iframe src="../../books/hot100/05-可视化/{html.escape(match.group(1).strip())}?embed=1" '
                    f'title="交互演示：{html.escape(Path(match.group(1).strip()).stem)}" '
                    'loading="lazy" scrolling="no"></iframe></div>'
                ),
                content,
            )
            # 章节导航(上一章/下一章)：首章没有“上一章”、末章没有“下一章”；
            # 链接为空时对应 HTML 片段为空串，整段不渲染。
            if index > 1:
                previous_link, previous_label = f"chapter-{index - 1:02d}.html", "← 上一章"
            else:
                previous_link, previous_label = "", ""
            if index < len(raw_chapters):
                next_link, next_label = f"chapter-{index + 1:02d}.html", "下一章 →"
            else:
                next_link, next_label = "", ""
            previous_html = f'<a class="nav-prev" data-chapter-nav="prev" href="{previous_link}">{previous_label}</a>' if previous_link else ""
            next_html = f'<a class="nav-next" data-chapter-nav="next" href="{next_link}">{next_label}</a>' if next_link else ""
            # 章节页 HTML 模板(reader)组成：
            #   面包屑 书架 › 模块 › 本章(aria 标注当前页)；页面顶部状态条内嵌“学习记录
            #   轮次/下次复习日期/完成一章/导出本章”控件；正文由 render_markdown
            #   产出；页尾章节导航含 目录/上一章/下一章。
            # 内联 <script>：contentId/moduleId 由 json.dumps 注入；loadStatus
            # 并发 fetch /api/library + /api/daily 填充状态与复习日期，
            # “完成一轮”POST /api/content/complete(题解章节走 /api/complete +
            # problem_id)，导出本章按钮的处理逻辑也在其中；接口不可达时提示
            # 当前无法连接学习服务。所有线上请求都必须有超时，避免页面按钮永久卡住。
            # On This Page：从渲染后的标题（toc 扩展已生成 id）提取 h2/h3 目录；
            # 与 Hot100 题解页一致，右栏始终保留，无标题时显示轻量占位。
            otp_items = re.findall(r'<h([23]) id="([^"]+)"[^>]*>(.*?)</h\1>', content)
            if str(chapter_id) == "transformer-rag-engineering:14":
                otp_items = re.findall(r'<h([234]) id="([^"]+)"[^>]*>(.*?)</h\1>', content)
            if otp_items:
                lis = "".join(
                    f'<li class="lv{level}"><a href="#{hid}">{re.sub("<[^>]+>", "", text).replace("*", "")}</a></li>'
                    for level, hid, text in otp_items
                )
            else:
                lis = '<li class="toc-empty">本页暂无小节</li>'
            otp_html = (
                '<aside class="sol-rail sol-rail-right shelf-page-rail" aria-label="本页目录">'
                '<div class="sol-rail-title">本页目录</div><div class="toc"><ul>'
                + lis
                + "</ul></div></aside>"
            )
            otp_class = " has-otp" if otp_items else ""
            topic_nav_html = chapter_topic_navigation(raw_chapters, index)
            reader = f'''<div class="shell">{topbar("..", "学习书架")}
<main class="reader" data-page-type="library/chapter" data-content-id="{html.escape(chapter_id)}"><nav class="breadcrumb" aria-label="章节导航"><a href="../../cockpit.html">🎛️ 中控台</a><span aria-hidden="true">›</span><a href="../index.html">学习书架</a><span aria-hidden="true">›</span><a href="index.html">{html.escape(definition['title'])}</a><span aria-hidden="true">›</span><span aria-current="page">{html.escape(raw_chapter['title'])}</span></nav><div class="module-meta">{html.escape(definition['category'])} · 第 {index} / {len(raw_chapters)} 章 · <span class="muted">更新于 {book_updated}</span></div><h1>{html.escape(raw_chapter['title'])}</h1><div class="chapter-status" aria-label="学习记录"><span id="chapterStatus">正在确认账号状态</span><span id="chapterDue" class="due-line">登录后查看复习安排</span><div id="chapterNotice" class="notice" hidden>暂时无法连接学习服务，恢复连接后才能记录学习进度。</div><div class="guest-mode" id="chapterGuestGate" hidden><div><strong id="chapterGuestTitle">游客模式</strong><p id="chapterGuestCopy">本章正文可直接阅读；登录后可记录轮次、收藏并安排复习。</p></div><div class="guest-mode-actions"><a id="chapterGuestLogin" href="../../pages/login.html">登录</a><a class="primary" id="chapterGuestRegister" href="../../pages/register.html">注册</a></div></div><button id="completeChapter" class="complete-button" type="button" disabled>完成本章一轮</button><span class="auto-read-hint" title="登录后会按阅读时长自动记录一轮">登录后可记录学习轮次，正文阅读不受影响</span><button id="exportChapter" class="complete-button" type="button">导出本章</button><button id="favoriteChapter" class="complete-button fav-chapter" type="button" aria-pressed="false" disabled>⭐ 收藏</button><div id="chapterToast" class="toast" aria-live="polite"></div></div><div class="reader-grid{otp_class}"><div class="reader-body">{content}</div>{otp_html}</div><div class="chapter-complete-bottom"><button type="button" id="completeChapterBottom" class="complete-bottom-btn" disabled>✓ 完成本章一轮</button><span class="complete-bottom-hint">读完点一下即可记录；停留 20 秒并读到文末也会自动记一次</span></div><nav class="chapter-nav" aria-label="章节导航"><a class="nav-toc" href="index.html">目录</a>{previous_html}{next_html}</nav></main></div>'
<script>const contentId={json.dumps(chapter_id, ensure_ascii=False)},moduleId={json.dumps(definition['id'], ensure_ascii=False)};const button=document.getElementById('completeChapter'),status=document.getElementById('chapterStatus'),notice=document.getElementById('chapterNotice'),toast=document.getElementById('chapterToast'),dueLine=document.getElementById('chapterDue');const shortTime=(value)=>{{if(!value)return '';return InterviewForgeTime.formatDateTime(value,{{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}})}};async function loadStatus(){{try{{const [libraryResponse,dailyResponse]=await Promise.all([fetch('/api/library',{{cache:'no-store'}}),fetch(`/api/daily?module=${{encodeURIComponent(moduleId)}}`,{{cache:'no-store'}})]);if(!libraryResponse.ok||!dailyResponse.ok)throw new Error();const data=await libraryResponse.json();const daily=await dailyResponse.json();const info=data.contents[contentId]||{{rounds:0,last_activity_at:null}};status.textContent=`已完成 ${{info.rounds||0}} 轮${{info.last_activity_at?' · 最近 '+shortTime(info.last_activity_at):''}}`;button.disabled=false;notice.hidden=true;const dueItem=daily.contents.find(item=>item.content_id===contentId);if(dueItem){{const overdue=dueItem.due_date<daily.today;dueLine.textContent=`下次复习：${{String(dueItem.due_date).slice(5)}}${{overdue?'（已逾期）':''}}`;dueLine.classList.toggle('due-overdue',overdue)}}else{{dueLine.textContent='下次复习：—';dueLine.classList.remove('due-overdue')}}}}catch(_){{status.textContent='当前是静态浏览模式';button.disabled=true;notice.hidden=false;dueLine.textContent='下次复习：—';dueLine.classList.remove('due-overdue')}}}}button.addEventListener('click',async()=>{{button.disabled=true;button.textContent='记录中…';try{{const response=await fetch('/api/content/complete',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{module_id:moduleId,content_id:contentId}})}});const result=await response.json();if(!response.ok)throw new Error(result.error||'记录失败');const next=result.next_due?`（下次复习 ${{String(result.next_due).slice(5)}}）`:'';toast.textContent=`已记录第 ${{result.round_no}} 轮${{next}}`;button.textContent='完成本章一轮';await loadStatus()}}catch(error){{toast.textContent=error.message;button.disabled=false;button.textContent='完成本章一轮'}}}});
// ---- Ctrl+← / Ctrl+→ 切换上下章（与力扣一致）----
(function(){{
  // 仅章节页：页面上必须有章节导航容器
  if(!document.querySelector('.chapter-nav'))return;
  function isTyping(){{
    var el=document.activeElement;
    if(!el)return false;
    var tag=(el.tagName||'').toLowerCase();
    return tag==='input'||tag==='textarea'||tag==='select'||el.isContentEditable;
  }}
  document.addEventListener('keydown',function(e){{
    if(!(e.ctrlKey||e.metaKey))return;
    if(e.altKey||e.shiftKey)return;
    if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
    if(isTyping())return;
    var dir=e.key==='ArrowRight'?'next':'prev';
    var link=document.querySelector('[data-chapter-nav="'+dir+'"]');
    // 没有上一章/下一章时不拦截、不跳转
    if(!link||!link.getAttribute('href'))return;
    e.preventDefault();
    link.click();
  }});
}})();
document.querySelectorAll('.reader-body pre:not(.mermaid)').forEach(function(pre){{
pre.style.position='relative';
var btn=document.createElement('button');btn.type='button';btn.className='copy-btn';btn.textContent='复制';
btn.addEventListener('click',function(){{
var code=pre.querySelector('code');var text=(code||pre).innerText;
var done=function(ok){{btn.textContent=ok?'已复制':'复制失败';setTimeout(function(){{btn.textContent='复制'}},1200)}};
if(navigator.clipboard&&navigator.clipboard.writeText){{navigator.clipboard.writeText(text).then(function(){{done(true)}},function(){{done(false)}})}}
else{{var ta=document.createElement('textarea');ta.value=text;document.body.appendChild(ta);ta.select();var ok=document.execCommand('copy');ta.remove();done(ok)}}
}});
pre.appendChild(btn);
}});
var otpLinks=[].slice.call(document.querySelectorAll('.sol-rail-right .toc a[href^="#"]'));
if(otpLinks.length){{var otpMap=new Map(otpLinks.map(function(a){{return [a.getAttribute('href').slice(1),a]}}));
var io=new IntersectionObserver(function(es){{es.forEach(function(e){{if(e.isIntersecting){{otpLinks.forEach(function(a){{a.classList.remove('active')}});var a=otpMap.get(e.target.id);if(a)a.classList.add('active')}}}})}},{{rootMargin:'-12% 0px -78% 0px'}});
otpMap.forEach(function(a,id){{var h=document.getElementById(id);if(h)io.observe(h)}});}}

// ---- 记住上次浏览位置 ----
// 只存滚动位置，不存正文；用 localStorage 按「模块:章节」记录。
// 上限：最近 30 条 + 7 天有效期，两者任一超出即清理，避免无限增长。
(function(){{
  if(!document.querySelector('.reader-body'))return;
  var KEY='readingPos:v1';
  var MAX_ITEMS=30;
  var MAX_AGE_MS=7*24*60*60*1000;
  var here=moduleId+':'+contentId;
  var saveTimer=null, restored=false, hintEl=null, fixTimer=null;
  var totalCache=0, totalCacheAt=0, ignoreScrollUntil=0;

  function readAll(){{
    try{{var s=localStorage.getItem(KEY);return s?JSON.parse(s):{{}};}}catch(e){{return {{}};}}
  }}
  function writeAll(obj){{
    try{{
      var now=Date.now();
      var entries=Object.keys(obj).map(function(k){{return [k,obj[k]];}})
        .filter(function(e){{return e[1]&&typeof e[1].ratio==='number'&&(now-(e[1].ts||0))<MAX_AGE_MS;}})
        .sort(function(a,b){{return (b[1].ts||0)-(a[1].ts||0);}})
        .slice(0,MAX_ITEMS);
      if(!entries.length){{localStorage.removeItem(KEY);return;}}
      var out={{}};
      entries.forEach(function(e){{out[e[0]]=e[1];}});
      localStorage.setItem(KEY,JSON.stringify(out));
    }}catch(e){{}}
  }}
  function docTotal(){{
    var now=Date.now();
    if(!totalCache || now-totalCacheAt>1000){{
      totalCache=Math.max(document.documentElement.scrollHeight-window.innerHeight,1);
      totalCacheAt=now;
    }}
    return totalCache;
  }}
  function currentPos(){{
    var total=docTotal();
    return {{y:Math.round(window.scrollY),ratio:Math.min(1,Math.max(0,window.scrollY/total))}};
  }}
  function save(){{
    if(!restored)return;
    var p=currentPos();
    var all=readAll();
    if(p.y<40){{ if(all[here]){{delete all[here];writeAll(all);}} return; }}
    all[here]={{y:p.y,ratio:p.ratio,ts:Date.now()}};
    writeAll(all);
  }}
  function scheduleSave(){{
    if(!restored)return;
    if(saveTimer)clearTimeout(saveTimer);
    saveTimer=setTimeout(save,600);
  }}
  function scrollToQuiet(y){{
    // 页面全局的 scroll-behavior:smooth 会让 scrollTo 变成动画，
    // 恢复位置与「回到顶部」都需要瞬时跳转，故显式用 instant 并兜底。
    ignoreScrollUntil=Date.now()+120;  // 这段滚动是程序触发的，不算用户操作
    try{{
      window.scrollTo({{top:y,left:0,behavior:'instant'}});
    }}catch(e){{
      var el=document.documentElement;
      var prev=el.style.scrollBehavior;
      el.style.scrollBehavior='auto';
      window.scrollTo(0,y);
      el.style.scrollBehavior=prev;
    }}
  }}
  function showHint(){{
    if(hintEl||!document.body)return;
    hintEl=document.createElement('div');
    hintEl.className='reading-pos-hint';
    hintEl.innerHTML='<span>已回到上次阅读位置</span><button type="button">回到顶部</button>';
    hintEl.querySelector('button').addEventListener('click',function(){{
      if(fixTimer){{clearInterval(fixTimer);fixTimer=null;}}
      window.__readingPosRestoreUntil=0;   // 恢复结束，后续滚动正常计进度
      scrollToQuiet(0);
      hintEl.classList.remove('show');
    }});
    document.body.appendChild(hintEl);
    requestAnimationFrame(function(){{hintEl.classList.add('show');}});
    var hintHideTimer=setTimeout(function(){{ if(hintEl) hintEl.classList.remove('show'); }},10000);
    var hintStartY=window.scrollY;
    function hintHideNow(){{ if(hintHideTimer){{clearTimeout(hintHideTimer);hintHideTimer=null;}} if(hintEl)hintEl.classList.remove('show'); }}
    function hintOnScroll(){{ if(Date.now()<=ignoreScrollUntil)return; if(Math.abs(window.scrollY-hintStartY)>80)hintHideNow(); }}
    window.addEventListener('wheel',hintHideNow,{{passive:true,once:true}});
    window.addEventListener('touchmove',hintHideNow,{{passive:true,once:true}});
    window.addEventListener('pointerdown',hintHideNow,{{once:true}});
    window.addEventListener('scroll',hintOnScroll,{{passive:true}});
  }}

  function restore(){{
    var all=readAll();
    var rec=all[here];
    if(!rec||typeof rec.ratio!=='number'){{restored=true;return;}}
    if(Date.now()-(rec.ts||0)>MAX_AGE_MS){{restored=true;return;}}
    var total=docTotal();
    var target=Math.round((rec.ratio||0)*total);
    // 图片懒加载会让 scrollHeight 变化；若按像素与按比例差太多，优先按比例
    if(target<40){{restored=true;return;}}
    // 标记：恢复期间的滚动不计入自动判定的阅读进度
    window.__readingPosRestoreUntil=Date.now()+1600;
    scrollToQuiet(target);
    restored=true;
    showHint();
    // 图片陆续加载后高度会变，短时间内多次校正，直到稳定或用户主动滚动
    var tries=0, userScrolled=false;
    function onUserScroll(){{userScrolled=true;}}
    window.addEventListener('pointerdown',onUserScroll,{{passive:true}});
    window.addEventListener('keydown',onUserScroll);
    window.addEventListener('wheel',onUserScroll,{{passive:true,once:true}});
    window.addEventListener('touchmove',onUserScroll,{{passive:true,once:true}});
    window.addEventListener('scroll',function(){{
      // scrollToQuiet 自身触发的滚动不算用户拖动，避免刚恢复就被误取消
      if(Date.now()>ignoreScrollUntil)userScrolled=true;
    }},{{passive:true}});
    fixTimer=setInterval(function(){{
      tries++;
      if(userScrolled||tries>8){{clearInterval(fixTimer);fixTimer=null;return;}}
      var t2=Math.round((rec.ratio||0)*docTotal());
      if(Math.abs(window.scrollY-t2)>60)scrollToQuiet(t2);
    }},250);
  }}

  window.addEventListener('scroll',scheduleSave,{{passive:true}});
  window.addEventListener('resize',function(){{totalCache=0;}},{{passive:true}});
  document.addEventListener('visibilitychange',function(){{ if(document.hidden)save(); }});
  window.addEventListener('pagehide',save);
  restore();
}})();

// ---- 自动判定「已看过」：停留满 3 分钟 + 滚动到 80% ----
(function(){{
  if(!document.querySelector('.chapter-status'))return;
  // 短章节 3 分钟读不完，改为 20 秒：只要认真读完就自动记一轮
  var READ_MS=20*1000;        // 需要累计可见阅读时长
  var SCROLL_GOAL=0.8;        // 需要滚动到的文档深度
  var visibleMs=0, lastTick=0, maxScroll=0, done=false, autoTried=false;

  var docCache=0, docCacheAt=0, scrollRaf=0;
  function docDepth(){{
    var now=Date.now();
    // 缓存文档总高度：滚动事件里不再每帧读取 scrollHeight 触发强制布局。
    if(!docCache || now-docCacheAt>1000){{
      docCache=Math.max(document.documentElement.scrollHeight-window.innerHeight,1);
      docCacheAt=now;
    }}
    return Math.min(1,Math.max(0,window.scrollY/docCache));
  }}
  function scheduleProgress(){{
    if(scrollRaf)return;
    scrollRaf=requestAnimationFrame(function(){{scrollRaf=0;progress();}});
  }}
  function progress(){{
    // 若刚由「上次浏览位置」恢复滚动，这一次不算用户阅读进度，
    // 否则一进页面就满足 80% 会立刻误判已读。
    if(window.__readingPosRestoreUntil && Date.now() < window.__readingPosRestoreUntil)return;
    maxScroll=Math.max(maxScroll,docDepth());
  }}

  // 可见性：隐藏时暂停累计
  function tick(){{
    var now=Date.now();
    if(!document.hidden&&lastTick)visibleMs+=now-lastTick;
    lastTick=now;
  }}
  function maybeAuto(){{
    if(done||autoTried)return;
    if(visibleMs<READ_MS||maxScroll<SCROLL_GOAL)return;
    autoTried=true;
    var btn=document.getElementById('completeChapter');
    var toast=document.getElementById('chapterToast');
    // 已手动点过（按钮禁用中）就不重复
    if(!btn||btn.disabled)return;
    fetch('/api/content/complete',{{
      method:'POST',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{module_id:moduleId,content_id:contentId}})
    }}).then(function(r){{return r.ok?r.json():Promise.reject();}})
      .then(function(res){{
        done=true;
        if(toast){{toast.style.color='var(--success)';
          toast.textContent='已读满 '+Math.round(READ_MS/1000)+' 秒且读到文末，自动记为第 '+res.round_no+' 轮';}}
        if(typeof loadStatus==='function')loadStatus();
      }})
      .catch(function(){{autoTried=false;}});
  }}

  // 每 5 秒累计一次可见时长，并检查是否达标
  lastTick=Date.now();
  setInterval(function(){{
    tick();progress();maybeAuto();
  }},5000);
  window.addEventListener('scroll',scheduleProgress,{{passive:true}});
  window.addEventListener('resize',function(){{docCache=0;}},{{passive:true}});
  document.addEventListener('visibilitychange',function(){{
    if(document.hidden){{tick();lastTick=0;}}else{{lastTick=Date.now();}}
  }});
  window.addEventListener('beforeunload',function(){{tick();}});
  progress();
}})();

// ---- 章节收藏：写入 favorites 表，收藏中心按模块筛选 ----
(function(){{
  var btn=document.getElementById('favoriteChapter');
  if(!btn)return;
  var URL_KEY='/library/'+moduleId+'/chapter-'+(contentId.indexOf(':')>=0?contentId.split(':').pop():contentId)+'.html';
  function paint(on){{
    btn.setAttribute('aria-pressed',on?'true':'false');
    btn.textContent=on?'⭐ 已收藏':'⭐ 收藏';
  }}
  function key(){{ return 'content:'+moduleId+':'+contentId; }}
  // 初始状态只在账号确认后读取；游客不会发起私有请求。
  guestAuth.ready().then(function(session){{
    if(session.status!=='authenticated')return;
    return fetch('/api/favorites',{{cache:'no-store'}}).then(function(r){{return r.ok?r.json():Promise.reject()}})
      .then(function(d){{
        var k='content:'+contentId;
        var list=Array.isArray(d.ids)?d.ids:[];
        paint(list.indexOf('content:'+moduleId+':'+contentId)>=0 || list.indexOf(k)>=0);
      }});
  }}).catch(function(){{}});
  btn.addEventListener('click',async function(){{
    if(!await requireChapterAuth('收藏本章'))return;
    btn.disabled=true;
    var h1=document.querySelector('.reader h1')||document.querySelector('h1');
    guestAuth.request('/api/favorites/toggle',{{
      method:'POST',headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{
        target_type:'content',
        target_id:moduleId+':'+contentId,
        module_id:moduleId,
        module_title:(document.querySelector('.breadcrumb a:nth-of-type(3)')||{{}}).textContent||moduleId,
        title:h1?h1.textContent.trim():contentId,
        url:URL_KEY
      }})
    }},'收藏本章').then(function(r){{return r.ok?r.json():Promise.reject()}})
      .then(function(res){{
        paint(res.favorited);
        var t=document.getElementById('chapterToast');
        if(t){{t.style.color=res.favorited?'var(--success)':'';t.textContent=res.favorited?'已收藏，可在「我的收藏」中找到':'已取消收藏';}}
      }})
      .catch(function(error){{var t=document.getElementById('chapterToast');if(t)t.textContent=error&&error.category==='unauthorized'?'登录状态已失效，请重新登录后收藏':'收藏失败，请重试';}})
      .finally(function(){{btn.disabled=false;}});
  }});
}})();

// 底部「完成本章」按钮：与顶部状态条按钮行为一致，点击后同步状态
(function(){{
  var bottom=document.getElementById('completeChapterBottom');
  var topBtn=document.getElementById('completeChapter');
  if(!bottom||!topBtn)return;
  bottom.addEventListener('click',function(){{ topBtn.click(); }});
  // 顶部按钮状态变化时同步底部（进行中/已完成/禁用）
  var obs=new MutationObserver(function(){{
    bottom.disabled=topBtn.disabled;
    bottom.textContent=topBtn.textContent.indexOf('完成')>=0?'✓ 完成本章一轮':'已完成 ✓';
    bottom.classList.toggle('done',topBtn.textContent.indexOf('完成')<0);
  }});
  obs.observe(topBtn,{{childList:true,characterData:true,subtree:true,attributes:true}});
}})();
loadStatus();document.getElementById('exportChapter').addEventListener('click',async()=>{{try{{const css=await (await fetch('../assets/library.css?v={ASSET_VERSION}')).text();const reader=document.querySelector('main.reader');const html='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+document.title+'</title><style>'+css+'</style></head><body>'+reader.outerHTML+'</body></html>';const blob=new Blob([html],{{type:'text/html'}});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=document.title.replace(/[\\\\/:*?"<>|]/g,'_')+'.html';document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);toast.textContent='已导出本章 HTML'}}catch(_){{toast.textContent='导出失败，请检查网络后重试'}}}});</script>'''
            reader = apply_chapter_reader_layout(reader, topic_nav_html)
            reader = repair_contents(reader, (chapter["title"] for chapter in raw_chapters))
            # 章节脚本写在单行模板中，为避免重复维护整段 HTML，在生成前统一注入
            # 请求超时、状态检查和线上错误提示。这样所有章节页都由同一权威源产生。
            chapter_helpers = (
                "function fetchWithTimeout(input,options,timeout=12000){const controller=new AbortController();const request=Object.assign({},options||{},{signal:controller.signal});const timer=setTimeout(()=>controller.abort(),timeout);return fetch(input,request).finally(()=>clearTimeout(timer));}"
                "function readableError(error,fallback){return error&&error.name==='AbortError'?'请求超时，请检查网络后重试':(error&&error.message)||fallback;}"
                "var guestAuth=window.InterviewForgeGuestAuth;var authStatus='checking';var chapterSessionKey='';"
                "function paintChapterAuth(session){authStatus=session&&session.status||'error';document.body.classList.remove('auth-checking','is-authenticated','is-guest','auth-error');document.body.classList.add(authStatus==='authenticated'?'is-authenticated':authStatus==='guest'?'is-guest':'auth-error');var gate=document.getElementById('chapterGuestGate');gate.hidden=authStatus==='authenticated';document.getElementById('chapterGuestTitle').textContent=authStatus==='error'?'登录状态暂未确认':'游客模式';document.getElementById('chapterGuestCopy').textContent=authStatus==='error'?'正文仍可直接阅读。当前网络暂时无法确认账号状态，可稍后重试，或先登录/注册；完成后会回到本章。':'本章正文可直接阅读；登录后可记录轮次、收藏并安排复习。';var page=location.pathname+location.search+location.hash;document.getElementById('chapterGuestLogin').href=guestAuth.authHref('../../pages/login.html',page);document.getElementById('chapterGuestRegister').href=guestAuth.authHref('../../pages/register.html',page);if(authStatus!=='authenticated'){status.textContent=authStatus==='error'?'账号状态未确认 · 正文可阅读':'游客模式 · 正文可阅读';dueLine.textContent='登录后查看复习安排';notice.hidden=true;button.disabled=false;document.getElementById('completeChapterBottom').disabled=false;document.getElementById('favoriteChapter').disabled=false;}}"
                "async function requireChapterAuth(feature){try{await guestAuth.requireUser(feature);return true}catch(_){return false}}"
                "function handleChapterSession(session){if(!session||session.status==='checking')return;paintChapterAuth(session);if(session.status!=='authenticated'){chapterSessionKey='';return}var key=String(session.user&&(session.user.id||session.user.username)||'authenticated');if(chapterSessionKey===key)return;chapterSessionKey=key;loadStatus();}"
                "document.addEventListener('interviewforge:auth-change',function(event){if(event&&event.detail&&event.detail.status!=='checking')handleChapterSession(event.detail);});"
                "const topicRail=document.querySelector('.shelf-topic-rail');if(topicRail&&window.matchMedia('(max-width: 1280px)').matches)topicRail.open=false;"
            )
            chapter_reader_replacements = (
                (
                    "<script>const contentId=",
                    "<script>" + chapter_helpers + "const contentId=",
                    "章节脚本注入",
                ),
                (
                    "async function loadStatus(){try{",
                    "async function loadStatus(){if(authStatus!=='authenticated'){paintChapterAuth(guestAuth.getState());return}try{",
                    "章节状态认证门禁",
                ),
                (
                    "fetch('/api/library',",
                    "guestAuth.request('/api/library',",
                    "章节书架进度请求",
                ),
                (
                    "fetch(`/api/daily?module=${encodeURIComponent(moduleId)}`,",
                    "guestAuth.request(`/api/daily?module=${encodeURIComponent(moduleId)}`,",
                    "章节每日复习请求",
                ),
                (
                    "fetch('/api/content/complete',",
                    "guestAuth.request('/api/content/complete',",
                    "章节完成请求",
                ),
                (
                    "loadStatus();document.getElementById('exportChapter')",
                    "guestAuth.ready().then(handleChapterSession).catch(function(){paintChapterAuth({status:'error',reason:'session_check_failed'});});document.getElementById('exportChapter')",
                    "章节认证初始化",
                ),
                (
                    "}catch(_){status.textContent=",
                    "}catch(error){if(error&&error.category==='unauthorized'){paintChapterAuth(guestAuth.getState());return}status.textContent=",
                    "章节状态错误分类",
                ),
                (
                    "function maybeAuto(){\n    if(done||autoTried)return;",
                    "function maybeAuto(){\n    if(authStatus!=='authenticated'||done||autoTried)return;",
                    "章节自动记录认证门禁",
                ),
                (
                    "fetch('/api/content/complete',{",
                    "guestAuth.request('/api/content/complete',{",
                    "章节自动完成请求",
                ),
                (
                    "status.textContent='当前是静态浏览模式';",
                    "status.textContent='暂时无法读取本章记录';",
                    "章节状态兜底文案",
                ),
                (
                    "notice.hidden=false;dueLine.textContent=",
                    "notice.hidden=false;notice.textContent='暂时无法连接学习服务，请检查网络后重试。';toast.textContent=readableError(error, '暂时无法连接学习服务');dueLine.textContent=",
                    "章节网络错误提示",
                ),
                (
                    "const result=await response.json();",
                    "const result=await response.json().catch(()=>({}));",
                    "章节完成响应解析",
                ),
                (
                    "result.error||'记录失败'",
                    "result.error||'记录失败，请检查网络后重试'",
                    "章节完成错误兜底",
                ),
                (
                    "toast.textContent=error.message;",
                    "toast.textContent=readableError(error,'记录失败，请检查网络后重试');",
                    "章节完成异常文案",
                ),
                (
                    f"const css=await (await fetch('../assets/library.css?v={ASSET_VERSION}')).text();",
                    f"const cssResponse=await fetchWithTimeout('../assets/library.css?v={chapter_style_version}');if(!cssResponse.ok)throw new Error('样式加载失败');const css=await cssResponse.text();",
                    "章节导出样式请求",
                ),
                (
                    "catch(_){toast.textContent='导出失败，请检查网络后重试'}",
                    "catch(error){toast.textContent='导出失败：'+readableError(error,'请检查网络后重试')}",
                    "章节导出错误提示",
                ),
            )
            for old_fragment, new_fragment, label in chapter_reader_replacements:
                reader = _replace_required(reader, old_fragment, new_fragment, label)
            # 章节完成采取轻量乐观更新：先让本章轮数立即前进一步，失败时回滚
            # 文案与轮数；服务端成功后仍以 loadStatus() 的持久化结果为准。
            chapter_ui_replacements = (
                (
                    "dueLine=document.getElementById('chapterDue');const shortTime=",
                    "dueLine=document.getElementById('chapterDue');let chapterRounds=0;const notify=(message,kind)=>{if(window.InterviewForgeUI)window.InterviewForgeUI.showToast(toast,message,kind,0);else toast.textContent=message};const shortTime=",
                ),
                (
                    "const info=data.contents[contentId]||{rounds:0,last_activity_at:null};status.textContent=",
                    "const info=data.contents[contentId]||{rounds:0,last_activity_at:null};chapterRounds=Number(info.rounds||0);status.textContent=",
                ),
                (
                    "button.addEventListener('click',async()=>{button.disabled=true;button.textContent='记录中…';try{",
                    "button.addEventListener('click',async()=>{if(!button.dataset.fsrsRating){const picker=document.createElement('div');picker.className='review-rating-picker';picker.setAttribute('role','group');picker.setAttribute('aria-label','本次复习记忆情况');const prompt=document.createElement('span');prompt.textContent='回忆得怎样？';picker.appendChild(prompt);[['1','忘了'],['2','有点困难'],['3','记得'],['4','很轻松']].forEach(([grade,label])=>{const choice=document.createElement('button');choice.type='button';choice.textContent=label;choice.addEventListener('click',()=>{picker.remove();button.hidden=false;button.dataset.fsrsRating=grade;button.click()});picker.appendChild(choice)});button.hidden=true;button.parentNode.insertBefore(picker,button.nextSibling);return}const rating=Number(button.dataset.fsrsRating);delete button.dataset.fsrsRating;const previousStatus=status.textContent,previousDue=dueLine.textContent;chapterRounds+=1;status.textContent=`已完成 ${chapterRounds} 轮 · 正在同步…`;button.disabled=true;button.textContent='记录中…';notify('学习记录正在保存…','');try{",
                ),
                (
                    "body:JSON.stringify({module_id:moduleId,content_id:contentId})",
                    "body:JSON.stringify({module_id:moduleId,content_id:contentId,rating:rating})",
                ),
                (
                    "toast.textContent=`已记录第 ${result.round_no} 轮${next}`;button.textContent='完成本章一轮';await loadStatus()",
                    "chapterRounds=Number(result.round_no||chapterRounds);const ratingName={again:'忘了',hard:'有点困难',good:'记得',easy:'很轻松'}[result.rating_name]||'当前评分';notify(result.already_reviewed_today?`今天已记录过本章评分，沿用「${ratingName}」${next}`:`已记录第 ${result.round_no} 轮（${ratingName}）${next}`,'success');button.textContent='完成本章一轮';await loadStatus()",
                ),
                (
                    "catch(error){toast.textContent=readableError(error,'记录失败，请检查网络后重试');button.disabled=false;button.textContent='完成本章一轮'}",
                    "catch(error){chapterRounds=Math.max(0,chapterRounds-1);status.textContent=previousStatus;dueLine.textContent=previousDue;notify(readableError(error,'记录失败，请检查网络后重试'),'error');button.disabled=false;button.textContent='完成本章一轮'}",
                ),
            )
            if labs:
                direct_link = "location.hash.startsWith('#lab-')"
                if book_id in transformer_labs.CASE_STUDIES:
                    direct_link += "||location.hash==='#case-417'"
                reader = _replace_required(
                    reader, "function restore(){",
                    "function restore(){if(" + direct_link + "){restored=true;return;}",
                    "交互演示直达链接优先于阅读位置",
                )
            for old_fragment, new_fragment in chapter_ui_replacements:
                reader = _replace_required(
                    reader, old_fragment, new_fragment, "章节学习状态"
                )
            # FSRS 选择器已经改写点击处理器，登录门禁必须接在最终版本的入口处。
            reader = _replace_required(
                reader,
                "button.addEventListener('click',async()=>{if(!button.dataset.fsrsRating){",
                "button.addEventListener('click',async()=>{if(!await requireChapterAuth('记录本章学习进度'))return;if(!button.dataset.fsrsRating){",
                "章节完成登录门禁",
            )
            # Mermaid 依赖按需注入：只有正文含 .mermaid-diagram 的章节页才引入
            # mermaid 运行库与渲染驱动(library-mermaid.js)，其余页面零额外脚本；
            # 图表脚本使用独立版本号，避免影响其他前端资源缓存。
            diagram_scripts = ""
            if 'class="mermaid-diagram"' in content:
                defer = " defer" if labs else ""
                driver = " defer data-lab-diagrams" if labs else ""
                driver_version = LIBRARY_MERMAID_VERSION + ("-progressive" if labs else "")
                diagram_scripts = (
                    f'<script{defer} src="../assets/mermaid-11.16.1.min.js?v={LIBRARY_MERMAID_VERSION}"></script>'
                    f'<script{driver} src="../assets/library-mermaid.js?v={driver_version}"></script>'
                )
            # 术语注释：词典由服务端维护（assets/glossary.json 由
            # interview_forge/data/glossary.py 导出），前端只做匹配与展示。
            glossary_scripts = (
                f'<script src="../assets/term-tooltip.js?v={ASSET_VERSION}"></script>'
                f'<script>(function(){{'
                f'function go(){{if(!window.GlossaryEngine)return;'
                f'GlossaryEngine.init({{root:document.querySelector(".reader-body"),'
                f'glossaryUrl:"../assets/glossary.json",style:"underline",trigger:"hover",'
                f'scopeKey:moduleId}});}}'
                f'if(document.readyState==="loading"){{document.addEventListener("DOMContentLoaded",go);}}'
                f'else{{go();}}}})();</script>'
            )
            # 学习时长埋点：每 30 秒心跳 + 页面隐藏补报（年度报告用）
            engagement_scripts = (
                f'<script src="../assets/engagement-tracker.js?v={ASSET_VERSION}" defer></script>'
            )
            # 左侧「本专题目录」自动定位到当前章节并居中。
            # 目录链接是 target=_blank（新标签打开）或同页跳转，两种情况下新页面的
            # 目录都会从顶部开始 —— 把当前章节滚到中间，一眼就能看到自己在第几章。
            rail_scripts = (
                '<script>(function(){'
                'var rail=document.querySelector(".shelf-topic-links");if(!rail)return;'
                'function focusCurrent(){'
                'var cur=rail.querySelector(".shelf-topic-link.current");if(!cur)return;'
                'var rr=rail.getBoundingClientRect(),cr=cur.getBoundingClientRect();'
                'var target=rail.scrollTop+(cr.top-rr.top)-rr.height/2+cr.height/2;'
                'rail.scrollTop=Math.max(0,target);}'
                'if(document.readyState==="loading")'
                'document.addEventListener("DOMContentLoaded",focusCurrent);'
                'else focusCurrent();'
                'window.addEventListener("load",focusCurrent);'
                '})();</script>'
            )
            chapter_scripts = (diagram_scripts + glossary_scripts
                               + engagement_scripts + rail_scripts)
            glossary_head = (
                f'<link rel="stylesheet" href="../assets/term-tooltip.css?v={ASSET_VERSION}">'
            )
            # 超长章节（代码块特别多）按代码块做浏览器的离屏渲染跳过：不改变阅读
            # 顺序、不折叠内容，但滚到视口前不排版/绘制整块代码，避免一屏一屏地
            # 为几十个 Pygments 高亮块反复布局。320px 是实测代码块平均高度，接近
            # 真实文档高度，避免滚动条大幅跳动。
            long_chapter_head = ""
            if content.count('<div class="codehilite"') >= 45:
                long_chapter_head = (
                    '<style>'
                    '.reader-body .codehilite{content-visibility:auto;contain-intrinsic-size:auto 310px;margin:16px 0;}'
                    '.reader-body .codehilite pre{margin:0;}'
                    '@media(max-width:560px){.reader-body .codehilite{contain-intrinsic-size:auto 520px;}}'
                    '</style>'
                )
            (module_dir / filename).write_text(
                document(
                    f'{raw_chapter["title"]} · InterviewForge',
                    reader,
                    "../assets/library.css",
                    chapter_scripts,
                    css_version=chapter_style_version,
                    extra_head=glossary_head + long_chapter_head + lab_head,
                ),
                encoding="utf-8",
            )
        # 书架使用登记表中的人工整理标题，避免源文件里的临时标题、章节名或
        # “副本”等文件管理字样出现在课程卡片上。源标题只用于无登记标题时兜底。
        # 模块 dict 组装：显示名优先登记表 title、缺省回书名；about 优先登记表人工
        # 文案、缺省由 module_about 自动提取(双轨设计，见 module_about 注释)。
        module = {
            **definition,
            "title": definition["title"] or book_title,
            "chapter_count": len(chapters),
            "chapters": chapters,
            "url": f"{definition['id']}/index.html",
            "about": definition.get("about") or module_about(text, f"{definition['category']} · {len(chapters)} 章，按章节系统学习；每章都支持多轮复习记录。"),
        }
        modules.append(module)
        # 给每章补上相对模块首页的链接(chapter-NN.html)，模块页 JS 用它拼卡片；
        # 最后生成模块首页 index.html(模块页 = 统计/简介/进度/筛选/卡片)。
        page_chapters = [
            {**chapter, "href": f"chapter-{index:02d}.html"}
            for index, chapter in enumerate(chapters, 1)
        ]
        if is_hot200:
            from scripts.build.build_hot200_dashboard import render_dashboard
            dashboard = render_dashboard(HOT100_ROOT)
            if need_render:
                build_cache.mark_built(cache, "book:" + rel_source, src_sha, book_outputs)
        else:
            directory = transformer_labs.directory(labs, book_id) if labs else ""
            module_page = module_index_page(module, page_chapters, after_hero=directory)
            dashboard = document(f'{module["title"]} · InterviewForge', module_page, "../assets/library.css",
                                 extra_head=transformer_labs.preview_assets(book_id) if labs else "")
        (module_dir / "index.html").write_text(dashboard, encoding="utf-8")
    if book_ids is None:
        removed_chapter_pages = _cleanup_stale_chapter_pages(expected_chapter_pages)
        if removed_chapter_pages:
            print(f"Removed stale library chapter pages: {removed_chapter_pages}")
    from scripts.build.ai_employment_research import register as register_employment_research
    if book_ids is None:
        register_employment_research(modules, routes, search_entries)
    # 按显式学习顺序表重排模块卡片与分类按钮；未登记的新模块追加到末尾。
    module_order = MODULE_ORDER + [
        str(module["id"]) for module in modules if str(module["id"]) not in MODULE_ORDER
    ]
    modules.sort(key=lambda module: module_order.index(str(module["id"])))
    # manifest.json = modules + routes，是“静态生成 ↔ 动态服务”之间的唯一契约文件：
    #   - modules：全部模块信息(章节数/章节列表)，study_server 的 /api/library
    #     据此聚合完成数、轮次与进度条；
    #   - routes：URL → {module_id, content_id} 映射，/api/content/complete、
    #     /api/complete 记录事件时据此反查，写进 SQLite 的 content_events。
    manifest = {"modules": modules, "routes": routes}
    _write_shelf_file("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    # 搜索资产：search-index.json 用紧凑分隔符(去掉多余空格)减小体积；
    # search.html 全文搜索页(见 search_page 的客户端评分说明)。
    if book_ids is None:
        search_entries.extend(public_question_entries())
    _write_shelf_file("search-index.json", json.dumps(search_entries, ensure_ascii=False, separators=(",", ":")))
    _write_shelf_file("search.html", search_page(len(search_entries)))
    build_bookshelf(modules)
    build_cache.save_cache(HOT100_ROOT, cache)
    print(f"Library modules: {len(modules)}; chapters: {sum(module['chapter_count'] for module in modules)}")


def build_bookshelf(modules: list[dict[str, object]]) -> None:
    # 书架总页 index.html(build_bookshelf)：
    #   模块卡片网格(标题/分类/章节数/进度条) + 分类筛选按钮(纯客户端切换
    #   显隐)；页面 JS 启动时 fetch /api/library 填进度条、/api/daily 填
    #   “全书架待复习”汇总与各模块角标上的待复习数；接口不可达时静默降级
    #   (进度条保持 0、汇总区保持提示文案)，保证静态打开也能浏览。
    # 分类图标与主色：学习形态决定整体观感，分类图标用于卡片与筛选胶囊。
    _module_icons = {
        # 系统学习
        'Java 语言': ('☕', '#f59e0b'), '计算机基础': ('🖥️', '#0ea5e9'),
        '数据存储': ('🗄️', '#3b82f6'), 'Web 与框架': ('🌿', '#22c55e'),
        '分布式与工程': ('🌐', '#06b6d4'), '编程基础与训练': ('📘', '#6366f1'),
        '大模型应用': ('✨', '#d946ef'),
        # 面试题库
        'Agent 面试题': ('🛠️', '#14b8a6'), '大模型面试题': ('🎓', '#a855f7'),
        '后端与算法题': ('🧩', '#8b5cf6'), '面试方法论': ('🎯', '#ef4444'),
        # 面经与实战
        '公司面经': ('📰', '#22c55e'), '产品与框架拆解': ('🔍', '#0ea5e9'),
        '项目与手撕': ('💻', '#f59e0b'), '岗位与进阶': ('🚀', '#d946ef'),
    }
    _cat_default = ('📗', '#22c55e')

    # 学习形态：顶层分组。分类归属决定它出现在哪一组下。
    _TRACKS = [
        ('系统学习', '从零开始连续阅读的课程，适合打基础', '📚'),
        ('面试题库', '复习高频面试问答，练习企业笔试与机试', '🎯'),
        ('面经与项目实战', '阅读公司面经，练习项目表达与代码手撕', '📰'),
    ]
    _CAT_TRACK = {
        'Java 语言': '系统学习', '计算机基础': '系统学习', '数据存储': '系统学习',
        'Web 与框架': '系统学习', '分布式与工程': '系统学习',
        '编程基础与训练': '系统学习', '大模型应用': '系统学习',
        'Agent 面试题': '面试题库', '大模型面试题': '面试题库',
        '后端与算法题': '面试题库', '面试方法论': '面试题库', '企业题库': '面试题库',
        '公司面经': '面经与项目实战', '产品与框架拆解': '面经与项目实战',
        '项目与手撕': '面经与项目实战', '岗位与进阶': '面经与项目实战',
    }
    _cat_icon_default = _cat_default
    def _cat_icon(cat):
        return _module_icons.get(cat, _cat_default)
    def _track_of(cat):
        return _CAT_TRACK.get(cat, '系统学习')
    hub_dir = OUTPUT_ROOT / "exam-practice"
    hub_dir.mkdir(exist_ok=True)
    (hub_dir / "index.html").write_text(
        document("企业笔试与机试 · 学习书架", exam_shelf.exam_hub_body(topbar("..")),
                 "../assets/library.css", exam_shelf.EXAM_PROGRESS, extra_head=exam_shelf.EXAM_HEAD),
        encoding="utf-8",
    )
    exam_card = (
        '<article class="module-card" data-module-id="exam-practice" data-category="企业题库" data-track="面试题库" '
        f'data-search-modules="{exam_shelf.EXAM_SEARCH_MODULES}" '
        'data-search="企业题库 企业笔试与机试 真题 企业高频题解 企业高频算法题库 企业机考真题 '
        '华为 od 机试题库 ai 岗笔试真题导航 ai 岗机试真题库 选择题练习 acm 编程题 '
        '算法 术语 手撕 阿里 网易 京东 小米 拼多多 携程 字节 腾讯 美团 机考">'
        '<div class="card-head"><span class="module-icon" aria-hidden="true">💻</span>'
        '<h2><a href="exam-practice/index.html">企业笔试与机试</a></h2></div>'
        '<div class="module-meta"><span>企业题库</span><span>编程题 · 选择题</span></div>'
        '<a class="module-link" href="exam-practice/index.html">进入题库 →</a></article>'
    )
    shelf_modules = [m for m in modules if m["id"] not in exam_shelf.TRACKED_MODULES]
    module_cards = exam_card + "".join(f'<article class="module-card" data-module-id="{html.escape(str(module["id"]))}" data-category="{html.escape(module["category"])}" data-track="{html.escape(_track_of(module["category"]))}" data-search="{html.escape((module["title"] + " " + module["category"]).lower())}"><div class="card-head"><span class="module-icon" aria-hidden="true" style="color:{_cat_icon(module["category"])[1]};background:color-mix(in srgb,{_cat_icon(module["category"])[1]} 13%,transparent)">{_cat_icon(module["category"])[0]}</span><h2><a href="{html.escape(module["url"])}" target="_blank" rel="noopener noreferrer">{html.escape(module["title"])}</a></h2><span class="module-due-badge" data-module-due="{html.escape(str(module["id"]))}" hidden>待复习 0</span></div><div class="module-meta"><span>{html.escape(module["category"])}</span><span>{module["chapter_count"]} {module.get("unit", "章")}</span></div><div class="module-progress-row"><span class="module-progress-pct" data-module-pct="{module["id"]}">0%</span><div class="module-progress"><span data-module-progress="{module["id"]}" data-hue="{_cat_icon(module["category"])[1]}" style="width:0%;background:linear-gradient(90deg,{_cat_icon(module["category"])[1]},var(--success))"></span></div></div><a class="module-link" href="{html.escape(module["url"])}" target="_blank" rel="noopener noreferrer">进入课程 →</a></article>' for module in shelf_modules)
    # ---- 两层导航数据：学习形态（顶层）+ 分类（第二层）----
    # 每个形态下的分类按「模块数从多到少」排，常用的靠前。
    shelf_categories = ["企业题库", *(m["category"] for m in shelf_modules)]
    track_stats = []
    for track_name, track_desc, track_icon in _TRACKS:
        cat_counts = {}
        for category in shelf_categories:
            if _track_of(category) == track_name:
                cat_counts[category] = cat_counts.get(category, 0) + 1
        cat_items = sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        track_stats.append((track_name, track_icon, track_desc, cat_items, sum(cat_counts.values())))

    track_cards = "".join(
        f'<button type="button" class="track-card" data-track-filter="{html.escape(name)}">'
        f'<span class="track-ico" aria-hidden="true">{icon}</span>'
        f'<span class="track-body"><strong>{html.escape(name)}</strong>'
        f'<span class="track-desc">{html.escape(desc)}</span>'
        f'<span class="track-meta">{mod_n} 个入口 · '
        f'{html.escape("、".join(c for c, _ in cat_items[:3]))}</span></span>'
        f'<span class="track-go" aria-hidden="true">→</span></button>'
        for name, icon, desc, cat_items, mod_n in track_stats
    )

    track_cards += (
        '<button type="button" class="track-card" id="projectNotesTrack" data-track-filter="项目学习笔记" hidden style="display:none">'
        '<span class="track-ico" aria-hidden="true">📓</span>'
        '<span class="track-body"><strong>项目学习笔记</strong><span class="track-desc">项目历程、工程选择与面试追问</span></span>'
        '<span class="track-go" aria-hidden="true">→</span></button>'
    )

    # 分类胶囊按形态分组渲染：切到某个形态时只显示该形态的分类，减少干扰。
    cat_groups = []
    for name, _, _, cat_items, _ in track_stats:
        chips = "".join(
            f'<button type="button" data-cat-filter="{html.escape(cat)}">'
            f'{_cat_icon(cat)[0]} {html.escape(cat)}<span class="chip-n">{n}</span></button>'
            for cat, n in cat_items
        )
        cat_groups.append(
            f'<div class="chip-group" data-track-group="{html.escape(name)}" hidden>{chips}</div>'
        )
    cat_groups_html = "".join(cat_groups)

    index_body = f'''<div class="shell">{topbar(".", "学习书架")}<div class="workspace-account" id="workspaceAccount" role="group" aria-label="账号与协作"></div><section class="hero"><h1>学习书架</h1><p>按「学习形态」找到想看的内容：系统学习打基础、面试题库临考背、面经实战看真实情况。每个章节都支持多轮学习记录与到期复习。</p></section><section id="shelfDueSummary" class="shelf-due-summary" data-phone-before="shelfBookHeading" aria-label="全书架待复习"><span>正在读取全书架待复习…</span></section>
<div class="shelf-nav" aria-label="书架导航">
  <div class="track-row" id="shelfTracks">{track_cards}</div>
  <div class="shelf-tools">
    <label class="shelf-search" data-phone-before="shelfTracks"><span class="sr-only">搜索书籍、章节和题目</span><input id="shelfSearch" type="search" placeholder="搜索书籍、章节和题目…" autocomplete="off"></label>
    <label id="shelfScopeLabel" hidden><input type="checkbox" id="shelfScope"> 仅搜索当前分类</label>
    <div class="chip-row" id="chipRow" aria-label="分类筛选" hidden><button type="button" data-cat-filter="" class="active">本类全部<span class="chip-n" id="chipAllCount"></span></button>{cat_groups_html}</div>
    <p class="shelf-result" id="shelfResult" aria-live="polite"></p>
  </div>
</div>
<h2 id="shelfBookHeading" hidden>书籍</h2><main class="module-grid" id="moduleGrid">{module_cards}</main><section id="chapterHits" class="chapter-hits" aria-label="章节和题目搜索结果" hidden></section><section class="fav-entry" aria-label="收藏中心"><a class="fav-entry-card" href="../pages/favorites.html"><span class="fav-entry-ico" aria-hidden="true">⭐</span><span class="fav-entry-body"><strong>我的收藏</strong><span>集中查看你在题目和章节里收藏的内容，可按来源筛选</span></span><span class="fav-entry-count" id="favEntryCount" hidden></span><span class="fav-entry-go" aria-hidden="true">→</span></a></section><div class="workspace-utilities" id="workspaceUtilities" role="group" aria-label="页面工具"></div></div><script src="../assets/shelf-filters.js?v=3"></script><script>function fetchWithTimeout(input,options,timeout=12000){{const controller=new AbortController();const request=Object.assign({{}},options||{{}},{{signal:controller.signal}});const timer=setTimeout(()=>controller.abort(),timeout);return fetch(input,request).finally(()=>clearTimeout(timer));}}fetch('/api/library',{{cache:'no-store'}}).then(r=>r.ok?r.json():Promise.reject()).then(data=>document.querySelectorAll('[data-module-progress]').forEach(bar=>{{const info=data.modules[bar.dataset.moduleProgress]||{{completed:0,total:1}};const pct=Math.round(info.completed/info.total*100);bar.style.width=`${{pct}}%`;const pctEl=document.querySelector(`[data-module-pct="${{bar.dataset.moduleProgress}}"]`);if(pctEl)pctEl.textContent=pct+'%'}})).catch(()=>{{}});fetch('/api/favorites',{{cache:'no-store'}}).then(function(r){{return r.ok?r.json():Promise.reject()}}).then(function(d){{var n=(d.stats&&d.stats.__total__)||0;var el=document.getElementById('favEntryCount');if(el&&n){{el.textContent=n+' 条';el.hidden=false;}}}}).catch(function(){{}});fetch('/api/daily',{{cache:'no-store'}}).then(r=>r.ok?r.json():Promise.reject()).then(daily=>{{const summary=daily.summary||{{}};const total=summary.contents||0,overdue=summary.overdue_contents||0;const el=document.getElementById('shelfDueSummary');if(el){{el.innerHTML=total?`<span><strong>全书架待复习 ${{total}} 章</strong>${{overdue?`（逾期 ${{overdue}}）`:''}}，完成一轮后自动推进下次复习</span><a class="shelf-due-go" href="#moduleGrid">去各模块复习 →</a>`:`<span>今日全书架没有到期章节，可以继续学习新内容。</span>`}}document.querySelectorAll('[data-module-due]').forEach(badge=>{{const info=(summary.modules||{{}})[badge.dataset.moduleDue];if(info&&info.due){{badge.hidden=false;badge.textContent=`待复习 ${{info.due}}`;badge.classList.toggle('overdue',(info.overdue||0)>0)}}}})}}).catch(()=>{{}});</script>'''

    # 书架总页的两次状态请求使用统一超时，并在失败时给出可重试的可见提示；
    # 这里集中后处理长模板字符串，避免维护难以阅读的单行 HTML。
    index_body = index_body.replace(
        "<script>document.querySelectorAll",
        "<script>function fetchWithTimeout(input,options,timeout=12000){const controller=new AbortController();const request=Object.assign({},options||{},{signal:controller.signal});const timer=setTimeout(()=>controller.abort(),timeout);return fetch(input,request).finally(()=>clearTimeout(timer));}document.querySelectorAll",
    )
    index_body = index_body.replace("fetch('/api/library',", "fetchWithTimeout('/api/library',")
    index_body = index_body.replace("fetch('/api/daily',", "fetchWithTimeout('/api/daily',")
    index_body = index_body.replace(
        ").catch(()=>{});",
        ").catch(()=>{const el=document.getElementById('shelfDueSummary');if(el)el.innerHTML='<span>暂时无法读取学习记录，请检查网络后重试。</span> <button type=\"button\" onclick=\"location.reload()\">重试</button>';});",
    )
    # 书架公开内容先渲染；个人进度、收藏数和待复习只在认证状态确认后读取。
    index_body = index_body.replace(
        '<section id="shelfDueSummary" class="shelf-due-summary"',
        '<section class="guest-mode" id="shelfGuestMode" data-phone-before="shelfBookHeading" hidden aria-live="polite"><div><strong id="shelfGuestTitle">游客模式</strong><p id="shelfGuestCopy">全部课程、章节和全文搜索均可直接阅读；登录后可记录进度、收藏和安排复习。</p></div><div class="guest-mode-actions"><a id="shelfGuestLogin" href="../pages/login.html">登录</a><a class="primary" id="shelfGuestRegister" href="../pages/register.html">注册</a></div></section><section id="shelfDueSummary" class="shelf-due-summary auth-private"',
        1,
    )
    index_body = index_body.replace('class="module-progress-row"', 'class="module-progress-row auth-private"')
    index_body = index_body.replace('class="module-due-badge"', 'class="module-due-badge auth-private"')
    personal_start = index_body.rfind("<script>function fetchWithTimeout")
    personal_fetch = index_body.find("fetchWithTimeout('/api/library'", personal_start)
    if personal_start < 0 or personal_fetch < 0:
        raise RuntimeError("书架个人状态脚本锚点缺失")
    shelf_auth_prefix = (
        "var guestAuth=window.InterviewForgeGuestAuth;"
        "function paintShelfAuth(session){var status=session&&session.status||'error';document.body.classList.remove('auth-checking','is-authenticated','is-guest','auth-error');document.body.classList.add(status==='authenticated'?'is-authenticated':status==='guest'?'is-guest':'auth-error');var gate=document.getElementById('shelfGuestMode');gate.hidden=status==='authenticated';document.getElementById('shelfGuestTitle').textContent=status==='error'?'登录状态暂未确认':'游客模式';document.getElementById('shelfGuestCopy').textContent=status==='error'?'所有课程仍可直接阅读。当前网络暂时无法确认账号状态，可稍后重试，或先登录/注册；完成后会回到书架。':'全部课程、章节和全文搜索均可直接阅读；登录后可记录进度、收藏和安排复习。';var page=location.pathname+location.search+location.hash;document.getElementById('shelfGuestLogin').href=guestAuth.authHref('../pages/login.html',page);document.getElementById('shelfGuestRegister').href=guestAuth.authHref('../pages/register.html',page);}"
        "document.addEventListener('interviewforge:auth-change',function(event){if(event&&event.detail&&event.detail.status!=='checking')paintShelfAuth(event.detail);});"
    )
    index_body = index_body[:personal_fetch] + shelf_auth_prefix + "guestAuth.ready().then(function(session){paintShelfAuth(session);if(session.status!=='authenticated')return;" + index_body[personal_fetch:]
    personal_script_end = index_body.find("</script>", personal_fetch + len(shelf_auth_prefix))
    if personal_script_end < 0:
        raise RuntimeError("书架个人状态脚本结束锚点缺失")
    index_body = index_body[:personal_script_end] + "}).catch(function(){paintShelfAuth(guestAuth.getState());});" + index_body[personal_script_end:]
    index_body = index_body.replace("fetchWithTimeout('/api/library'", "guestAuth.request('/api/library'", 1)
    index_body = index_body.replace("fetchWithTimeout('/api/favorites'", "guestAuth.request('/api/favorites'", 1)
    index_body = index_body.replace("fetchWithTimeout('/api/daily'", "guestAuth.request('/api/daily'", 1)
    index_body = private_shelf_entry(index_body)
    index_body = shelf_reading_entry(index_body)
    # Windows 上索引页可能被浏览器/杀毒软件短暂占用；先写同目录临时文件再
    # 原子替换，避免直接截断写入偶发 OSError 后留下半个页面。
    # 书架首页也要加载埋点脚本（搜索关键词上报）
    index_body += (
        f'<script src="assets/engagement-tracker.js?v={ASSET_VERSION}" defer></script>'
    )
    _write_shelf_file("index.html", document("学习书架 · InterviewForge", index_body, "assets/library.css"))


# 入口约定：直接运行本文件 = 只重建书架；
# 从 build_hot100.py 进入则先重建 Hot 100 站，再 subprocess 调本文件重建书架，
# 之后 build_html_site.py 重建可视化等页面——三者在构建链上严格串行。
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--hot200-only", action="store_true", help="仅重建 Hot 200 补充题和书架索引")
    group.add_argument("--book", nargs="+", metavar="ID", help="只更新所选课程及书架、路由与搜索索引")
    args = parser.parse_args()
    build(hot200_only=args.hot200_only, book_ids=set(args.book) if args.book else None)
