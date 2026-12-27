"""Validate user-authored inputs and build untrusted, turn-local teaching evidence."""
from __future__ import annotations

import os
import re
import unicodedata
from typing import Any

from interview_forge.ai.chat import coach_client
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import page_is_relevant, referenced_problem_ids
from interview_forge.ai.tools.builtins.problem import public_hot100_problem
from interview_forge.core.web_access import is_admin_path, is_public_get, policy_key

# Reject recognizable credentials instead of changing the meaning of submitted
# code. Never put the matching value or the raw input into the validation error.
# Keep the protocol checks aligned with AgentHub coach_privacy and coach_input.
_CREDENTIAL = re.compile(
    r"""
    -----BEGIN[ \t]+(?:[A-Z0-9-]+[ \t]+)*PRIVATE[ \t]+KEY(?:[ \t]+BLOCK)?-----
    |(?<![a-z0-9])(?:
        sk-[a-z0-9_-]{12,}
        |(?:gh[pousr]_|github_pat_|glpat-|hf_|xox[baprs]-|sk_live_|rk_live_)[a-z0-9_-]{16,}
        |(?:AKIA|ASIA)[a-z0-9]{16}
        |AIza[a-z0-9_-]{35}
        |eyJ[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+
        |Bearer\s+[a-z0-9._~+/=-]{6,}
        |Authorization["']?\s*[:=]\s*["']?Basic\s+[a-z0-9+/=]{8,}
        |[a-z][a-z0-9+.-]{0,31}://[^\s/:@]*:[^\s/@]+@
        |(?:forge_session|leetcode_session|csrftoken)["']?\s*(?::|=(?!=))\s*["']?[^\s"';,]{3,}
    )
    """,
    re.IGNORECASE | re.VERBOSE | re.ASCII,
)

_ASSIGNMENT = re.compile(
    r"""
    (?:
        (?<![a-z0-9])(?:
            pass(?:word|wd|phrase|code)|pwd|secret
            |(?:api|private|secret|access|secret[ _-]?access)[ _-]?key
            |(?:client|app|api)[ _-]?secret
            |(?:access|refresh|session|auth|bearer|service|coach)[ _-]?token
            |authorization(?!["']?\s*[:=]\s*["']?(?:Bearer|Basic)\b)|cookie|sessionid
            |token(?=["'`]?\s*[:=]\s*(?:(?:str|string|bytes)\s*=\s*)?
                (?:["'`]|[a-z0-9_.~-]{0,64}[\d.~-]|[a-z]{20,}))
        )\b
        |密码|口令|密钥|秘钥|私钥|令牌
    )
    ["'`]?\s*(?::\s*(?:str|string|bytes)\s*=(?!=)|:=?|=(?!=)|是|\bis\b)\s*
    (?:
        "[^"\r\n]{4,}"|'[^'\r\n]{4,}'|`[^`\r\n]{4,}`
        |(?![a-z_][a-z0-9_.]*[\[(])[a-z0-9_!@#$%+./~=-]{6,}
    )
    """,
    re.IGNORECASE | re.VERBOSE | re.ASCII,
)


_PAGE_REFERENCE = re.compile(
    r"[a-z][a-z0-9+.-]{0,31}://|www\.|\b(?:mailto|file|javascript):|\bdata:[^\s,]*,"
    r"|(?:^|[\s\"'(<:：=,，。；、「『“‘])(?:[a-z]:[\\/]|\\\\|//\w|(?:\.{0,2}|~)[\\/][^\s/])"
    r"|(?<![a-z0-9_])(?:user|learner|student|subject|actor)[_ -]?(?:id|uuid|name)?[\"']?\s*[:：=]"
    r"|(?:用户|学员|学习者|学生)(?:名|编号|标识|ID)\s*[:：=]"
    r"|(?a:\b(?:conversation|thread|session|run|turn|account)[_ -]?(?:id|uuid)\b)[\"']?\s*[:=]"
    r"|(?a:(?<![a-z0-9])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?![a-z0-9]))"
    r"|(?a:[a-z0-9._%+-]{1,64}@[a-z0-9.-]{1,253}\.[a-z]{2,})",
    re.IGNORECASE,
)


def scan_variants(value: str) -> tuple[str, ...]:
    """Keep raw boundaries too. Removing an invisible separator can join two words."""
    text = unicodedata.normalize("NFKC", value)
    normalized = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return (value,) if normalized == value else (value, normalized)


# Retain the site rules for short credentials and prefixed configuration keys.
_SITE_CREDENTIAL = re.compile(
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
       |密码|密钥|令牌|口令|秘钥|私钥)["'`]?\s*(?::=|=(?!=)|[:：]|是|\bis\b)\s*(?!(?:str|string|bytes)\s*=(?!=))["'`]?[^\s"';,]{3,}
    """
)

def _private(text: str, *, page: bool = False) -> bool:
    keys = tuple(filter(None, map(os.environ.get, coach_client._DOMAINS)))
    return any(
        any(key in value for key in keys) or _CREDENTIAL.search(value) or _ASSIGNMENT.search(value)
        or _SITE_CREDENTIAL.search(value) or (page and _PAGE_REFERENCE.search(value))
        for value in scan_variants(text)
    )


_PERSONAL = re.compile(
    r"(?<!\d)1[3-9]\d{9}(?!\d)|(?:身份证号?|真实姓名|家庭住址|手机号|个人邮箱)(?:\s*[:：=是为]|\s+)\s*\S"
)


def contains_private_text(value: Any) -> bool:
    """Guard diagnostic JSON leaves, including server-derived titles and proposed feedback."""
    if isinstance(value, dict):
        return any(contains_private_text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return any(contains_private_text(v) for v in value)
    if not isinstance(value, str):
        return False
    return _private(value, page=True) or any(_PERSONAL.search(text) for text in scan_variants(value))


def check_inputs(payload: dict) -> None:
    # Scan before page truncation, whitespace normalization and request hashing.
    page = payload.get("page_context")
    fields = list(page.values()) if isinstance(page, dict) else []
    for text in (payload.get("message"), payload.get("practice_snapshot"), *fields):
        if not isinstance(text, str):
            continue
        if "\x00" in text or re.search(r"[\ud800-\udfff]", text):
            raise ValueError("输入包含无效字符。")
        if _private(text):
            raise ValueError("内容可能包含凭据，请移除密钥、密码或登录信息后重试。")


def shareable_page(page: PageContext | None) -> PageContext | None:
    """Older drawers can send headings and selections from private surfaces."""
    if not page or page.page_type in {"history", "cockpit", "leetcode"}:
        return None
    path = policy_key(page.path.partition("?")[0].partition("#")[0])
    if not path or is_admin_path(path) or "?" in path or "#" in path:
        return None
    if path in {"/pages/ai-assistant.html", "/pages/history.html", "/pages/leetcode-connect.html", "/cockpit.html"}:
        return None
    if (path + "/").startswith(("/api/", "/library/interview-qa-study/")):
        return None
    if path.startswith("/library/") and not is_public_get(path):
        return None
    return page


def _safe_text(value: str | None, limit: int) -> str | None:
    if not value or not value.strip() or contains_private_text(value):
        return None
    return value[:limit]


def turn_page(message: str, page: PageContext | None, mode: str, *, page_action: bool) -> PageContext | None:
    """Use the same page evidence for public notes and the visual's subject."""
    if not page or page.selected_text or page.chapter_excerpt:
        return page
    # A mode can be inferred from ordinary words. It isn't evidence that
    # the user is asking about the page behind the drawer.
    text = unicodedata.normalize("NFKC", message)
    text = re.sub(r"#\s*(\d{1,9})(?![\d.])", r"第\1题", text)
    targets = referenced_problem_ids(text)
    if targets and page.problem_id and page.problem_id not in targets:
        return None
    if page_action and page.page_type in ("problem", "library/chapter"):
        return page
    return page if page_is_relevant(text, page, mode) else None


def turn_fields(page: PageContext | None, mode: str, snapshot: str | None) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if mode != "auto":
        fields["study_mode"] = mode
    if mode == "code" and snapshot:
        fields["practice_snapshot"] = snapshot
    if page is None:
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
