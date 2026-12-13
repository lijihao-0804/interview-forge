"""Enrich Hot 200 from doocs/leetcode + LeetCode's public example inputs.

Two independent, idempotent steps:

* ``--statements`` downloads each problem's official Chinese statement from the
  doocs/leetcode mirror when that statement contains figures, stores the
  pictures under ``assets/leetcode/`` and writes
  ``books/hot200-extra/statements/<id>.md`` (built into the chapter as
  ``### 官方题面``).
* ``--examples`` reads LeetCode's public ``exampleTestcases`` for each problem,
  computes the expected output with this repository's published Python solution
  (the same reference used by ``check_hot200_acm_examples``) and appends any new
  cases to ``data/acm/hot200-extra.json``.

Run: ``python -m scripts.maintenance.enrich_hot200 --statements --examples``
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import re
import ssl
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup  # noqa: E402

from scripts.build.build_hot200_extra import FENCE, sections  # noqa: E402

MANIFEST = ROOT / "data/hot200-extra.json"
ACM_CATALOG = ROOT / "data/acm/hot200-extra.json"
STATEMENT_DIR = ROOT / "books/hot200-extra/statements"
IMAGE_DIR = ROOT / "assets/leetcode"
IMAGE_PREFIX = "https://__LC_IMG_ROOT__/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SSL = ssl.create_default_context()
SSL.check_hostname = False
SSL.verify_mode = ssl.CERT_NONE


def http_get(url: str, binary: bool = False, timeout: int = 40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL) as resp:
        data = resp.read()
    return data if binary else data.decode("utf-8", "replace")


def graphql(slug: str) -> dict:
    query = "query q($s:String!){question(titleSlug:$s){translatedContent exampleTestcases content}}"
    body = json.dumps({"query": query, "variables": {"s": slug}}).encode()
    req = urllib.request.Request(
        "https://leetcode.cn/graphql/", data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": UA, "Referer": "https://leetcode.cn/problemset/"},
    )
    with urllib.request.urlopen(req, timeout=30, context=SSL) as resp:
        return json.loads(resp.read().decode()).get("data", {}).get("question") or {}


def download_image(src: str) -> str:
    if not src.startswith(("http://", "https://")):
        return ""
    ext = Path(urlparse(src).path).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}:
        ext = ".png"
    name = f"lc-{hashlib.sha1(src.encode()).hexdigest()[:14]}{ext}"
    dest = IMAGE_DIR / name
    if dest.exists():
        return name
    try:
        data = http_get(src, binary=True, timeout=45)
        if not data:
            return ""
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return name
    except Exception:  # noqa: BLE001 - a single missing image must not abort enrichment
        return ""


def inline(node, in_code: bool = False) -> str:
    if isinstance(node, str):
        return node.replace("\xa0", " ")
    name = getattr(node, "name", None)
    if name is None:
        return str(node).replace("\xa0", " ")
    if name == "br":
        return "\n"
    if name in ("strong", "b"):
        text = "".join(inline(c, in_code) for c in node.children).strip()
        return f"**{text}**" if text else ""
    if name in ("em", "i"):
        text = "".join(inline(c, in_code) for c in node.children).strip()
        return f"*{text}*" if text else ""
    if name == "code":
        return "`" + node.get_text().replace("\xa0", " ") + "`"
    if name == "sup":
        return "^" + "".join(inline(c, in_code) for c in node.children) + "^"
    if name == "sub":
        return "~" + "".join(inline(c, in_code) for c in node.children) + "~"
    if name == "a":
        text = "".join(inline(c, in_code) for c in node.children).strip()
        href = node.get("href", "")
        return f"[{text}]({href})" if text and href else text
    if name == "img":
        alt = (node.get("alt") or "").strip()
        filename = download_image(node.get("src", ""))
        return f"![{alt}]({IMAGE_PREFIX}{filename})" if filename else ""
    return "".join(inline(c, in_code) for c in node.children)


def list_md(node) -> str:
    lines = []
    for index, li in enumerate(node.find_all("li", recursive=False), 1):
        parts, nested = [], []
        for child in li.children:
            if getattr(child, "name", None) in ("ul", "ol"):
                nested.append(child)
            else:
                parts.append(inline(child))
        marker = f"{index}. " if node.name == "ol" else "- "
        lines.append(marker + "".join(parts).strip())
        for sub in nested:
            lines.extend("  " + line for line in list_md(sub).splitlines())
    return "\n".join(lines)


def html_to_md(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    parts = []
    for child in soup.children:
        name = getattr(child, "name", None)
        if name is None:
            continue
        if name in ("p", "div"):
            text = inline(child).strip()
        elif name == "pre":
            code = child.get_text("\n").strip()
            text = "```text\n" + code + "\n```" if code else ""
        elif name in ("ul", "ol"):
            text = list_md(child)
        elif name == "blockquote":
            text = "\n".join("> " + line for line in inline(child).strip().splitlines())
        elif name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            text = f"{'#' * int(name[1])} {inline(child).strip()}"
        elif name == "img":
            text = inline(child).strip()
        elif name == "table":
            text = ""
        else:
            text = inline(child).strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts).strip()


_BUCKETS: dict[str, list[str]] = {}


def doocs_folders(pid: int) -> list[str]:
    base = pid // 100 * 100
    bucket = f"{base:04d}-{base + 99:04d}"
    if bucket not in _BUCKETS:
        try:
            listing = json.loads(http_get(f"https://api.github.com/repos/doocs/leetcode/contents/solution/{bucket}"))
            _BUCKETS[bucket] = [x["name"] for x in listing if x.get("type") == "dir"]
        except Exception:
            _BUCKETS[bucket] = []
    return _BUCKETS[bucket]


def doocs_statement(pid: int, slug: str) -> str:
    folder = next((n for n in doocs_folders(pid) if n.startswith(f"{pid:04d}.")), None)
    if not folder:
        return ""
    base = pid // 100 * 100
    bucket = f"{base:04d}-{base + 99:04d}"
    url = f"https://raw.githubusercontent.com/doocs/leetcode/main/solution/{bucket}/{quote(folder)}/README.md"
    try:
        text = http_get(url)
    except Exception:
        return ""
    match = re.search(r"<!-- description:start -->(.*?)<!-- description:end -->", text, re.S)
    body = match.group(1) if match else text
    if "<img" not in body:
        return ""
    md = html_to_md(body)
    return md if len(md) > 40 else ""


def enrich_statements(only: set[int], delay: float) -> tuple[int, int]:
    items = json.loads(MANIFEST.read_text(encoding="utf-8"))
    STATEMENT_DIR.mkdir(parents=True, exist_ok=True)
    written = images = 0
    for p in items:
        pid = p["id"]
        if only and pid not in only:
            continue
        before = set(x.name for x in IMAGE_DIR.glob("*")) if IMAGE_DIR.exists() else set()
        md = doocs_statement(pid, p["slug"])
        time.sleep(delay)
        if not md:
            continue
        (STATEMENT_DIR / f"{pid}.md").write_text(md + "\n", encoding="utf-8")
        written += 1
        after = set(x.name for x in IMAGE_DIR.glob("*"))
        images += len(after - before)
        print(f"  statement {pid}: {len(md)} chars, +{len(after - before)} images", flush=True)
    return written, images


def reference_env(pid: int):
    from scripts.check.native_acm_python import Interval, ListNode, Node, Point, run_reference
    path = ROOT / f"books/hot200-extra/solutions/{pid}.md"
    code = FENCE.search(sections(path.read_text(encoding="utf-8-sig"))["Python"])[2]
    env = {"Node": Node, "TreeNode": Node, "ListNode": ListNode, "Point": Point, "Interval": Interval}
    exec(compile(code, str(path), "exec"), env)  # noqa: S102 - trusted published reference
    return env, run_reference


def fetch_example_testcases(slugs: dict[int, str], batch: int = 20) -> dict[int, str]:
    """Fetch public ``exampleTestcases`` for many problems with few GraphQL calls."""
    result: dict[int, str] = {}
    items = list(slugs.items())
    for start in range(0, len(items), batch):
        chunk = items[start:start + batch]
        fields = " ".join(f'q{pid}:question(titleSlug:"{slug}"){{exampleTestcases}}' for pid, slug in chunk)
        body = json.dumps({"query": "query {" + fields + "}"}).encode()
        req = urllib.request.Request(
            "https://leetcode.cn/graphql/", data=body, method="POST",
            headers={"Content-Type": "application/json", "User-Agent": UA, "Referer": "https://leetcode.cn/problemset/"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30, context=SSL) as resp:
                data = json.loads(resp.read().decode()).get("data") or {}
            for pid, _ in chunk:
                raw = (data.get(f"q{pid}") or {}).get("exampleTestcases") or ""
                result[pid] = raw
        except Exception as exc:  # noqa: BLE001
            print(f"  batch {start}: ERROR {exc!r}", flush=True)
        time.sleep(0.3)
    return result


def enrich_examples(only: set[int], delay: float, max_official: int = 3) -> int:
    rows = json.loads(ACM_CATALOG.read_bytes())
    manifest = {p["id"]: p for p in json.loads(MANIFEST.read_text(encoding="utf-8"))}
    # Design classes need a bespoke operation/constructor contract; their official
    # operation arrays do not always line up with the adapter, so keep the
    # reviewed authored cases and never auto-append official examples for them.
    design_pids = {244, 251, 271, 281, 288, 308, 346, 348, 353, 359, 362, 379, 428, 431, 716}
    wanted = {}
    for p in rows:
        pid = int(p["id"].split("-")[1])
        if (not only or pid in only) and pid not in design_pids:
            wanted[pid] = manifest[pid]["slug"]
    by_pid = fetch_example_testcases(wanted)
    added_total = 0
    for row in rows:
        pid = int(row["id"].split("-")[1])
        if pid not in by_pid:
            continue
        try:
            if not row["samples"]:
                continue
            arity = len(row["samples"][0]["input"].rstrip("\n").split("\n"))
            values = [json.loads(line) for line in (by_pid.get(pid) or "").splitlines() if line.strip()]
            if not values:
                print(f"  examples {pid}: none", flush=True)
                continue
            env, run_ref = reference_env(pid)
            existing = {s["input"] for s in row["samples"]}
            added = 0
            for index in range(0, len(values) - arity + 1, arity):
                chunk = values[index:index + arity]
                if len(chunk) != arity:
                    break
                stdin = "".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" for v in chunk)
                if stdin in existing or len(stdin.encode()) > 8192:
                    continue
                try:
                    expected = run_ref(pid, env, json.loads(json.dumps(chunk)))
                except Exception as exc:  # noqa: BLE001
                    print(f"  examples {pid}: skip ({exc!r})", flush=True)
                    continue
                row["samples"].append({
                    "name": f"力扣示例 {index // arity + 1}",
                    "input": stdin,
                    "expected": json.dumps(expected, ensure_ascii=False, separators=(",", ":")),
                    "source": "statement",
                })
                existing.add(stdin)
                added += 1
                if added >= max_official:
                    break
            added_total += added
            print(f"  examples {pid}: +{added}", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"  examples {pid}: ERROR {exc!r}", flush=True)
    ACM_CATALOG.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return added_total


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--statements", action="store_true")
    parser.add_argument("--examples", action="store_true")
    parser.add_argument("--only", type=int, nargs="*", default=[])
    parser.add_argument("--delay", type=float, default=0.25)
    args = parser.parse_args()
    only = set(args.only)
    if not args.statements and not args.examples:
        parser.error("choose --statements and/or --examples")
    if args.statements:
        w, imgs = enrich_statements(only, args.delay)
        print(f"statements written: {w}, images added: {imgs}")
    if args.examples:
        n = enrich_examples(only, args.delay)
        print(f"official cases added: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
