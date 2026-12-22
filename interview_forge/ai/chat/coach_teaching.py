"""Server-owned teaching capability and the only public view catalog."""
from __future__ import annotations

import re
import unicodedata

from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import referenced_problem_ids

PRESENTATION = "teaching-v1"
CODE_PRESENTATION = "code-v1"
STEPS = ("orient", "key", "demo", "attempt", "feedback", "transfer", "solution")
_CATEGORIES = ("boundary", "logic", "implementation", "complexity", "syntax")
_UNSUPPORTED_BREAK = re.compile(r"\r(?!\n)|[\v\f\x1c-\x1e\x85\u2028\u2029]")
CATALOG = {
    "lru_cache": 146, "binary_search": 704, "sliding_window": 3, "array": 283, "linked_list": 206,
    "tree": 94, "graph": 207, "dp": 70, "stack_queue": 20, "code_trace": 1,
}
# Reject invalid problem labels, never ordinary ordinals such as "第二次".
_BAD_NUMBER = r"(?:[零〇一二三四五六七八九十百千万两]+|[+\-−]\s*\d+|\d+\.\d+|0+(?!\d)|\d{10,})"
_INVALID_LABEL = re.compile(
    rf"(?:第\s*|(?<![\d.])){_BAD_NUMBER}\s*(?:道|号)?题"
    rf"|(?:题号|题目|力扣|(?<![a-z0-9_])(?:lc|leetcode|problem|exercise))\s*[:#]?\s*{_BAD_NUMBER}"
    r"|#\s*(?:[+\-−.]\s*\d|\d{10,}|\d+\.\d+|[零〇一二三四五六七八九十百千万两])", re.I,
)


def _source_lines(text: str) -> list[str]:
    if len(text) > 8000 or _UNSUPPORTED_BREAK.search(text):
        return []
    lines = text.splitlines()
    return lines if len(lines) <= 200 else []


def validate_extensions(payload: dict, mode: str) -> tuple[str | None, bool]:
    """Only an explicit editor attachment is verbatim source. ACM snapshots are mixed evidence."""
    step = payload.get("teaching_step")
    if "teaching_step" in payload and (mode != "hint" or step not in STEPS or "practice_snapshot" in payload):
        raise ValueError("仅逐步提示可单独选择一个教学阶段。")
    editor = "practice_source" in payload
    if editor:
        text = payload.get("practice_snapshot")
        if mode != "code" or payload["practice_source"] != "editor" or not isinstance(text, str) or not text.strip():
            raise ValueError("请在代码走查中附上本轮源代码。")
        if not _source_lines(text):
            raise ValueError("代码最多 8000 字符、200 行，仅支持 LF 或 CRLF 换行。")
    return step, editor


def annotation(value: object, source: str) -> dict | None:
    if type(value) is not dict or set(value) != {"v", "line", "category"}:
        return None
    line = value["line"]
    if (type(value["v"]) is not int or value["v"] != 1 or type(line) is not int
            or value["category"] not in _CATEGORIES):
        return None
    lines = _source_lines(source)
    if not 1 <= line <= len(lines) or not lines[line - 1].strip():
        return None
    return {"v": 1, "line": line, "category": value["category"]}


def offer(message: str, page: PageContext | None, mode: str, snapshot: str | None, *,
          personal: bool, step: str | None = None) -> dict | None:
    """Freeze eligibility with the original turn. Store no page text or private facts."""
    if ((mode, step) not in (("auto", None), ("hint", "demo")) or personal
            or snapshot is not None or (page and (page.selected_text or page.chapter_excerpt))):
        return None
    text = unicodedata.normalize("NFKC", message)
    text = re.sub(r"#\s*(\d{1,9})(?![\d.])", r"第\1题", text)
    targets = set(referenced_problem_ids(text))
    if page and page.page_type == "problem" and page.problem_id:
        targets.add(page.problem_id)
    if len(targets) > 1 or not targets.issubset(CATALOG.values()) or _INVALID_LABEL.search(text):
        return None
    return {"presentation": PRESENTATION, "problem_id": next(iter(targets), None)}


def restored_offer(metadata: dict) -> dict | None:
    # Pre-upgrade requests did not negotiate a view. Unknown POST outcomes
    # must retain the exact original wire shape when explicitly retried.
    value = metadata.get("teaching_offer")
    if ((metadata.get("study_mode", "auto"), metadata.get("teaching_step")) not in (("auto", None), ("hint", "demo"))
            or metadata.get("attachment_clipped")
            or not isinstance(value, dict) or set(value) != {"presentation", "problem_id"}
            or value["presentation"] != PRESENTATION):
        return None
    pid = value["problem_id"]
    return value if pid is None or (type(pid) is int and pid in CATALOG.values()) else None


def validated_view(value: object, expected: int | None = None) -> dict | None:
    if type(value) is not dict or set(value) != {"v", "kind", "example_id", "problem_id"}:
        return None
    kind = value["kind"]
    if (type(kind) is not str or kind not in CATALOG or type(value["v"]) is not int or value["v"] != 1
            or type(value["problem_id"]) is not int or value["problem_id"] != CATALOG[kind]
            or value["example_id"] != kind + "-v1" or (expected is not None and expected != CATALOG[kind])):
        return None
    return {"v": 1, "kind": kind, "example_id": kind + "-v1", "problem_id": CATALOG[kind]}


def project(run: dict, negotiated: dict | None) -> dict | None:
    if not negotiated or run.get("status") != "SUCCEEDED":
        return None
    return validated_view(run.get("teaching_view"), negotiated["problem_id"])


def sanitize_receipt(data: dict, message_id: str | None) -> None:
    """Never let a corrupt optional decoration prevent text history or replay."""
    data.pop("code_annotation", None)
    if "teaching_view" not in data:
        return
    usage = data.get("usage")
    if (not message_id or not isinstance(usage, dict) or usage.get("backend") != "agenthub"
            or validated_view(data["teaching_view"]) is None):
        data.pop("teaching_view")
