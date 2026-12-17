"""同步 Hot 100 原始笔记和扩展题源的力扣中文题面及配图。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

from interview_forge.core.paths import ROOT
HOT100 = ROOT / "books" / "hot100"
BUILD_HOT100 = ROOT / "scripts" / "build" / "build_hot100.py"
EXTENSION_SOURCE = HOT100 / "06-扩展题源"
ASSET_DIR = ROOT / "assets" / "leetcode"
LC_IMG_PREFIX = "https://__LC_IMG_ROOT__/"

HEADING_RE = re.compile(r"^\s*### 📝 算法笔记：(\d+)\.")
EXTENSION_STATEMENT_RE = re.compile(r"(?m)^### 题目与约束[ \t]*\n.*?(?=^### |\Z)", re.S)
HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Referer": "https://leetcode.cn/problemset/",
}


def fetch_statement(slug: str) -> str:
    query = (
        "query questionData($titleSlug: String!) { "
        "question(titleSlug: $titleSlug) { translatedContent } }"
    )
    payload = json.dumps({"query": query, "variables": {"titleSlug": slug}}).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            req = Request("https://leetcode.cn/graphql/", data=payload, headers=HEADERS)
            with urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data.get("data", {}).get("question", {}).get("translatedContent") or ""
            if content:
                return content
            raise RuntimeError("empty translatedContent")
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(2 * (2**attempt))
    raise RuntimeError(f"fetch {slug} failed: {last_error}")


def download_image(src: str) -> str:
    """下载力扣题面图片到 assets/leetcode/，返回问题页可用的相对路径。"""
    src = urljoin("https://leetcode.cn/", src) if src else ""
    if not src.startswith(("http://", "https://")):
        raise ValueError(f"unsupported image URL: {src!r}")
    ext = Path(urlparse(src).path).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}:
        ext = ".png"
    digest = hashlib.sha1(src.encode("utf-8")).hexdigest()[:14]
    filename = f"lc-{digest}{ext}"
    dest = ASSET_DIR / filename
    if not dest.exists():
        request = Request(src, headers={"User-Agent": HEADERS["User-Agent"]})
        with urlopen(request, timeout=30) as response:
            if not response.headers.get_content_type().startswith("image/"):
                raise ValueError(f"expected an image from {src}")
            data = response.read()
        if not data:
            raise ValueError(f"empty image from {src}")
        ASSET_DIR.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return filename


def inline_md(node, in_code: bool = False) -> str:
    if isinstance(node, str):
        text = node.replace("\xa0", " ")
        return text.replace("!=", "≠") if not in_code else text
    if node.name is None:
        text = str(node).replace("\xa0", " ")
        return text.replace("!=", "≠") if not in_code else text
    if node.name == "br":
        return "\n"
    if node.name in ("strong", "b"):
        text = "".join(inline_md(child, in_code) for child in node.children).strip()
        return f"**{text}**" if text else ""
    if node.name in ("em", "i"):
        text = "".join(inline_md(child, in_code) for child in node.children).strip()
        return f"*{text}*" if text else ""
    if node.name == "code":
        return "`" + node.get_text().replace("\xa0", " ") + "`"
    if node.name == "sup":
        return "^" + "".join(inline_md(child, in_code) for child in node.children) + "^"
    if node.name == "sub":
        return "~" + "".join(inline_md(child, in_code) for child in node.children) + "~"
    if node.name == "a":
        href = node.get("href", "")
        text = "".join(inline_md(child, in_code) for child in node.children).strip()
        return f"[{text}]({href})"
    if node.name == "img":
        alt = (node.get("alt") or "").strip()
        filename = download_image(node.get("src", ""))
        return f"![{alt}]({LC_IMG_PREFIX}{filename})"
    return "".join(inline_md(child, in_code) for child in node.children)


def list_md(node) -> str:
    lines: list[str] = []
    for index, li in enumerate(node.find_all("li", recursive=False), 1):
        content: list[str] = []
        nested: list[object] = []
        for child in li.children:
            if getattr(child, "name", None) in ("ul", "ol"):
                nested.append(child)
            else:
                content.append(inline_md(child))
        marker = f"{index}. " if node.name == "ol" else "- "
        lines.append(marker + "".join(content).strip())
        for nested_list in nested:
            for line in list_md(nested_list).splitlines():
                lines.append("  " + line)
    return "\n".join(lines)


def html_to_md(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    parts: list[str] = []
    inline_parts: list[str] = []
    for child in soup.children:
        if getattr(child, "name", None) in (None, "a", "b", "br", "code", "em", "i", "span", "strong", "sub", "sup"):
            inline_parts.append(inline_md(child))
            continue
        if inline_parts:
            parts.append("".join(inline_parts).strip())
            inline_parts.clear()
        if child.name == "div" and "example-block" in child.get("class", []):
            text = "<br>".join(inline_md(line).strip() for line in child.find_all("p", recursive=False))
        elif child.name in ("p", "div"):
            text = inline_md(child).strip()
        elif child.name == "pre":
            text = inline_md(child, in_code=True).strip().replace("\n", "<br>")
        elif child.name in ("ul", "ol"):
            text = list_md(child)
        elif child.name == "blockquote":
            text = "\n".join("> " + line for line in inline_md(child).strip().splitlines())
        elif child.name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            text = f"{'#' * int(child.name[1])} {inline_md(child).strip()}"
        else:
            text = inline_md(child).strip()
        if text:
            parts.append(text)
    parts.append("".join(inline_parts).strip())
    return "\n\n".join(part for part in parts if part)


def bullet_lines(markdown: str) -> list[str]:
    lines = ["- **📌 核心题意**：", ""]
    for line in markdown.splitlines():
        lines.append("  " + line if line.strip() else "")
    lines.append("")
    return lines


def replace_section_bullet(section: list[str], markdown: str) -> list[str]:
    bullet_index = next(
        (
            idx
            for idx, line in enumerate(section)
            if line.startswith("- **") and "📌 核心题意" in line
        ),
        None,
    )
    new_lines = bullet_lines(markdown)
    if bullet_index is None:
        insert_index = next(
            (idx for idx, line in enumerate(section) if line.startswith("- **")),
            None,
        )
        if insert_index is None:
            insert_index = next(
                (idx + 1 for idx, line in enumerate(section) if line.strip() == "------"),
                len(section),
            )
        return section[:insert_index] + new_lines + section[insert_index:]
    end_index = next(
        (
            idx
            for idx, line in enumerate(section[bullet_index + 1 :], bullet_index + 1)
            if line.startswith("- **")
        ),
        len(section),
    )
    return section[:bullet_index] + new_lines + section[end_index:]


def update_source_files(statements: dict[int, str]) -> tuple[int, int]:
    changed_files = 0
    changed_sections = 0
    for path in sorted(HOT100.glob("[0-9][0-9]-*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        output: list[str] = []
        index = 0
        file_changed = False
        while index < len(lines):
            match = HEADING_RE.match(lines[index])
            if not match:
                output.append(lines[index])
                index += 1
                continue
            pid = int(match.group(1))
            end = index + 1
            while end < len(lines) and not HEADING_RE.match(lines[end]):
                end += 1
            section = lines[index:end]
            statement = statements.get(pid)
            if statement:
                new_section = replace_section_bullet(section, statement)
                if new_section != section:
                    section = new_section
                    changed_sections += 1
                    file_changed = True
            output.extend(section)
            index = end
        if file_changed:
            path.write_text("\n".join(output), encoding="utf-8")
            changed_files += 1
    return changed_files, changed_sections


def update_extension_files(statements: dict[int, str]) -> int:
    changed = 0
    for path in sorted(EXTENSION_SOURCE.glob("*.md")):
        match = re.fullmatch(r"(\d{4,})-.+\.md", path.name)
        if not match:
            continue
        statement = statements.get(int(match.group(1)))
        if not statement:
            continue
        source = path.read_text(encoding="utf-8")
        replacement = f"### 题目与约束\n\n{statement.strip()}\n\n"
        updated, count = EXTENSION_STATEMENT_RE.subn(lambda _: replacement, source, count=1)
        if not count:
            raise ValueError(f"missing 题目与约束 heading: {path}")
        if updated != source:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return changed


def update_hardcoded_226(statement: str) -> bool:
    text = BUILD_HOT100.read_text(encoding="utf-8")
    pattern = re.compile(r"(### 题目与约束\n\n).*?(?=\n### 思路推导)", re.S)
    updated, count = pattern.subn(lambda m: m.group(1) + statement.strip() + "\n", text, count=1)
    if count:
        BUILD_HOT100.write_text(updated, encoding="utf-8")
    return bool(count)


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from scripts.build.build_hot100 import LEETCODE_SLUGS

    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--limit", type=int)
    selection.add_argument("--ids", type=int, nargs="+", metavar="ID")
    args = parser.parse_args()
    unknown = set(args.ids or ()) - LEETCODE_SLUGS.keys()
    if unknown:
        parser.error(f"no LeetCode slug for IDs: {', '.join(map(str, sorted(unknown)))}")
    targets = [(pid, LEETCODE_SLUGS[pid]) for pid in dict.fromkeys(args.ids or LEETCODE_SLUGS)]

    statements: dict[int, str] = {}
    for index, (pid, slug) in enumerate(targets, 1):
        if args.limit and index > args.limit:
            break
        try:
            html = fetch_statement(slug)
            md = html_to_md(html)
            if len(md) < 40:
                raise RuntimeError("markdown too short")
            statements[pid] = md
            print(f"[fetch] {pid} {slug} len={len(md)}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[fetch] FAIL {pid} {slug}: {exc}", file=sys.stderr, flush=True)
        time.sleep(0.2)

    if not statements or (args.ids and len(statements) != len(targets)):
        raise SystemExit("statement sync failed")

    files, sections = update_source_files(statements)
    print(f"source files changed: {files}; sections changed: {sections}")
    print(f"extension files changed: {update_extension_files(statements)}")

    if 226 in statements:
        print("hardcoded 226 updated:", update_hardcoded_226(statements[226]))


if __name__ == "__main__":
    main()
