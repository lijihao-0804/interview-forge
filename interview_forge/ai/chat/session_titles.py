"""Name the first successful exchange in the learner's own database."""

import json
import re
import unicodedata


_PRIVATE = re.compile(
    r"[\r\n@/\\<>\x60{}]|(?:https?:|www\.|\w\.[a-z]{2,}\b)|\d{6}|"
    r"(?:密码|密钥|邮箱|电话|身份证|手机号|我叫|我的名字|住址|令牌|password|secret|bearer|api[-_ ]?key)",
    re.I,
)
_TOPIC = re.compile(r"## ([一-鿿A-Za-z0-9 +#、·（）()\-]{2,24})")
_GENERIC = {"标题", "对话标题", "知识点", "主题", "学习助手", "新会话", "回答", "答案", "问题分析", "思路", "解题思路", "总结"}


def _private(text: str) -> bool:
    return bool(_PRIVATE.search(unicodedata.normalize("NFKC", text))) or any(
        unicodedata.category(c).startswith("C") for c in text
    )


def draft(message: str, mode: str, *, personal: bool, attachment: bool) -> tuple[str, bool]:
    """A safe provisional name, and whether the reply may refine it."""
    if personal:
        return "个人学习回顾", False
    if mode == "code":
        return "代码走查", False
    if attachment:
        return "资料讲解", False
    if _private(message):
        return "学习讨论", False
    text = " ".join(message.split())
    # Existing short titles stay recognizable if the model omits a heading.
    if len(text) <= 12:
        return text or "学习讨论", mode == "auto"
    text = text.strip(" 。？！?!，,")
    text = re.sub(r"^(?:(?:你好|麻烦你|可以帮我|请你|帮我|我想知道|请问|请|能不能)[ ，,]*)+", "", text)
    text = re.sub(r"^(?:详细)?(?:解释|介绍|讲解|演示)(?:一下|下)?\s*", "", text)
    return (text[:23].rstrip() + "…" if len(text) > 24 else text or "学习讨论"), mode == "auto"


def topic(answer: str) -> str | None:
    """Accept only a standalone, short first heading with a real answer below."""
    line, _, body = answer.strip().partition("\n")
    found = _TOPIC.fullmatch(line.rstrip("\r"))
    if not found or not body.strip():
        return None
    title = " ".join(found[1].split())
    if (len(title) < 2 or title in _GENERIC or _private(title)
            or not re.search(r"[一-鿿a-zA-Z]", title)):
        return None
    return title


def refine(connection, attempt, answer: str) -> None:
    """Same transaction as the assistant message and receipt, including GET recovery."""
    title = topic(answer)
    if not title:
        return
    row = connection.execute(
        """SELECT m.content, m.metadata_json FROM chat_request_ledger AS l
           JOIN chat_messages AS m ON m.id=l.user_message_id AND m.session_id=l.session_id
           WHERE l.session_id=? AND l.client_request_id=? AND l.turn_id=? AND l.status='started'
             AND m.role='user' AND NOT EXISTS (
               SELECT 1 FROM chat_messages WHERE session_id=m.session_id AND id<m.id
             )""",
        (attempt.session_id, attempt.client_request_id, attempt.turn_id),
    ).fetchone()
    if not row:
        return
    try:
        meta = json.loads(row[1])
    except (TypeError, ValueError):
        return
    if not isinstance(meta, dict) or meta.get("allow_topic") is not True:
        return
    provisional, eligible = draft(row[0], "auto", personal=False, attachment=False)
    if eligible:
        connection.execute("UPDATE chat_sessions SET title=? WHERE id=? AND title=?",
                           (title, attempt.session_id, provisional))
