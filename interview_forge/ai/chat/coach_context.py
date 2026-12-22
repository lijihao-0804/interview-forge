"""Validate user-authored inputs and build untrusted, turn-local teaching evidence."""
from __future__ import annotations

import re
from typing import Any

from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import page_is_relevant
from interview_forge.ai.tools.builtins.problem import public_hot100_problem

# Reject recognizable credentials instead of changing the meaning of submitted
# code. Never put the matching value or the raw input into the validation error.
_CREDENTIAL = re.compile(
    r"""(?ix)
    -----BEGIN[ ](?:[A-Z0-9]+[ ])*PRIVATE[ ]KEY-----
    |(?:[a-z][a-z0-9+.-]{0,31})://[^\s/@:]+:[^\s/@]+@
    |(?<![a-z0-9])(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|xox[baprs]-|hf_)[a-z0-9_-]{10,}
    |(?<![a-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}\b
    |\beyJ[\w-]{6,}\.[\w-]{6,}\.[\w-]{6,}
    |\bbearer\s+[a-z0-9._~+/=-]{6,}
    |(?<![a-z0-9])(?:authorization|cookie|set-cookie|forge_session|leetcode_session|csrftoken
       |(?:[a-z0-9]{1,32}[_-]){0,4}(?:api[_-]?key|access[_-]?key(?:[_-]?id)?|secret(?:[_-]?key)?
       |password|passwd|pwd|passphrase|passcode|sessionid|token|private[_-]?key|client[_-]?secret|access[_-]?token|refresh[_-]?token)
       |密码|密钥|令牌|口令|秘钥|私钥)["']?\s*(?::=|=(?!=)|[:：]|是|\bis\b)\s*["']?[^\s"';,]{3,}
    """
)

# Match the platform's page-reference exclusions before any outbound call.
_REFERENCE = re.compile(
    r"[a-z][a-z0-9+.-]{0,31}://|www\.|\b(?:mailto|file|javascript):|\bdata:[^\s,]*,"
    r"|(?:^|[\s\"'(<:：=])(?:[a-z]:[\\/]|\\\\|//\w|(?:\.{0,2}|~)[\\/][^\s/])"
    r"|(?:^|[^\w])(?:user|learner|student|subject|actor)[_ -]?(?:id|uuid|name)?[\"']?\s*[:：=]"
    r"|(?:用户|学员|学习者|学生)(?:名|编号|标识|ID)\s*[:：=]"
    r"|\b[^\s@]+@[^\s@]+\.[^\s@]+|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b",
    re.IGNORECASE,
)


def check_inputs(payload: dict) -> None:
    # Scan before page truncation, whitespace normalization and request hashing.
    page = payload.get("page_context")
    fields = list(page.values()) if isinstance(page, dict) else []
    for text in (payload.get("message"), payload.get("practice_snapshot"), *fields):
        if not isinstance(text, str):
            continue
        if "\x00" in text or re.search(r"[\ud800-\udfff]", text):
            raise ValueError("输入包含无效字符。")
        if _CREDENTIAL.search(text):
            raise ValueError("内容可能包含凭据，请移除密钥、密码或登录信息后重试。")


def _safe_text(value: str | None, limit: int) -> str | None:
    if not value or not value.strip() or _REFERENCE.search(value) or _CREDENTIAL.search(value):
        return None
    return value[:limit]


def turn_fields(message: str, page: PageContext | None, mode: str, snapshot: str | None) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if mode != "auto":
        fields["study_mode"] = mode
    if mode == "code" and snapshot:
        fields["practice_snapshot"] = snapshot
    if page is None:
        return fields
    relevant = (page.selected_text or page.chapter_excerpt or page_is_relevant(message, page, mode)
                or (mode in ("hint", "code", "review") and page.page_type in ("problem", "library/chapter")))
    if not relevant:
        return fields
    # Page metadata is not proof of a learner, progress, or permissions.
    # Only the server's public catalog may supply notes.
    context: dict[str, Any] = {}
    public = None
    if page.page_type == "problem" and page.problem_id:
        context["problem_id"] = page.problem_id
        public = public_hot100_problem(page.problem_id)
    if public:
        context["title"] = public["title"]
        notes = public["study_notes"]
        summary = "\n".join(f"{name}：{notes[key]}" for key, name in (
            ("method", "方法"), ("invariant", "不变量"), ("time", "时间复杂度"), ("space", "空间复杂度"),
        ) if notes.get(key))
        if safe := _safe_text(summary, 1500):
            context["public_notes"] = safe
    elif page.page_type in ("problem", "library/chapter", "guide", "other", None):
        if title := _safe_text(page.title, 200):
            context["title"] = title
    for key, limit in (("heading", 300), ("selected_text", 2000), ("chapter_excerpt", 2000)):
        if key == "heading" and page.page_type in ("history", "cockpit", "leetcode"):
            continue
        if value := _safe_text(getattr(page, key), limit):
            context[key] = value
    if context:
        fields["page_context"] = context
    return fields
