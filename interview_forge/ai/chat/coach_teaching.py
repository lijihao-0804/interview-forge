"""Server-owned teaching capability and the only public view catalog."""
from __future__ import annotations

import re
import unicodedata

from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import referenced_problem_ids

PRESENTATION = "teaching-v1"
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


def offer(message: str, page: PageContext | None, mode: str, snapshot: str | None, *, personal: bool) -> dict | None:
    """Freeze eligibility with the original turn. Store no page text or private facts."""
    if mode != "auto" or personal or snapshot is not None or (page and (page.selected_text or page.chapter_excerpt)):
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
    if (metadata.get("study_mode", "auto") != "auto" or metadata.get("attachment_clipped")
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
    if "teaching_view" not in data:
        return
    usage = data.get("usage")
    if (not message_id or not isinstance(usage, dict) or usage.get("backend") != "agenthub"
            or validated_view(data["teaching_view"]) is None):
        data.pop("teaching_view")
