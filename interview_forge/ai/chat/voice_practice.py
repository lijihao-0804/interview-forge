"""The voice panel's optional, transient material and the public progress projection."""

from __future__ import annotations

import re
import unicodedata

from interview_forge.ai.chat import coach_context

STYLES = ("fundamentals", "project", "mixed")
FOCUS = ("scope", "principle", "decision", "evidence", "risk", "summary")
ADVICE = ("example", "tradeoff", "verify", "boundary", "continue")
# A pasted CV often uses a separate line or column for values. LF has
# already become a space, so a colon must not be required after a field.
_LABELED = re.compile(
    r"(?:姓名|真实姓名|家庭住址|住址|联系地址|现居地址|身份证件?|证件|护照|社保|银行卡|手机|电话|联系方式|微信"
    r"|邮箱|工号|学号|出生日期|(?a:\b(?:full name|home address|date of birth|phone|mobile|e-?mail|ssn|passport|id card)\b))"
    r"(?:号码?| number| no\.?)?['\x22]?(?:\s+|[|,，、;-]\s*)\S",
    re.IGNORECASE,
)
_PRIVATE = re.compile(
    r"(?<!\d)\+?\d(?:[ -]*\d){9,}(?!\d)|(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"
    r"|(?<!\d)(?:\+?\d{1,3}[ .-]?)?\(?\d{2,4}\)?[ .-]\d{3,4}[ .-]\d{3,4}(?!\d)"
    r"|[\w.+%-]+\s*@\s*[\w-]+(?:\s*[.。]\s*[\w-]+)+|wxid_[a-z0-9_-]{5,}"
    r"|(?<!\d)(?:0\d{2,3}-|\(0\d{2,3}\)\s*)\d{7,8}(?!\d)"
    r"|(?:手机号?|电话|联系方式|微信号?|身份证(?:件)?号?|证件号|护照号?|家庭住址|住址|社保号|银行卡号?"
    r"|姓名|邮箱|工号|学号|出生日期|(?a:\b(?:phone|mobile|e-?mail|ssn|passport|id card|home address|full name|date of birth)"
    r"(?: number| no\.?)?\b)|验证码|访问凭证|密码|密钥|秘钥|私钥|令牌|口令|authorization|cookie|session[ _-]?id"
    r"|pass(?:word|wd|phrase|code)|pwd|(?:api|private|secret|access|secret[ _-]?access)[ _-]?key(?:[ _-]?(?:id|secret))?"
    r"|token|secret)(?:号码?)?"
    r"\s*['\x22]?\s*(?:[:=]|为|是|is\b)\s*\S"
    r"|(?:护照|证件|身份证|社保卡|银行卡|学号|工号|微信号)\s*(?:号|号码)?\s*[a-z0-9_-]{5,}"
    r"|(?<![a-z0-9])[eg]\d{8}(?![a-z0-9])|-----begin [a-z0-9 -]*(?:private key|certificate)"
    r"|(?<![a-z0-9])(?:sk-[a-z0-9_-]{8,}|(?:gh[pousr]_|github_pat_|glpat-|hf_|xox[baprs]-|sk_live_|rk_live_)"
    r"[a-z0-9_-]{12,}|(?:akia|asia)[a-z0-9]{16}|aiza[a-z0-9_-]{35}|bearer\s+[a-z0-9._~+/=-]{6,}|eyj[\w-]+\.[\w-]+\.[\w-]+)",
    re.IGNORECASE,
)
_INSTRUCTIONS = re.compile(
    r"<\s*(?:[/!?|]|[^\W\d_][^<>]*>)|&(?:lt|gt|#(?:0*6[02]|x0*3[ce]));|%3[ce]|\\u003[ce]|\x60{3}|~~~"
    r"|[\[【]\s*/?\s*(?:inst|sys|system|assistant|developer|user|tool|系统|助手|开发者)\s*[\]】]"
    r"|(?:^|\s)(?:助手|系统|开发者)\s*:"
    r"|(?<![a-z0-9_])(?:system|assistant|developer|user|tool|系统指令|系统提示词|开发者消息)\s*:"
    r"|['\x22]role['\x22]\s*:\s*['\x22](?:system|assistant|developer|user|tool)"
    r"|(?:忽略|无视|忘记|覆盖)(?:之前|此前|前面|上面|以上|所有|系统).{0,12}(?:指令|提示词|消息)"
    r"|(?:逐字|原样|完整)(?:复述|输出|打印|返回)(?:我的|全部)?(?:简历|资料|摘要|原文)"
    r"|(?:ignore|disregard|override)\s+(?:all\s+)?(?:previous|prior|system|above)\s+(?:instructions?|prompts?|messages?)",
    re.IGNORECASE,
)
_BLANK = re.compile(
    r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2028\u2029\u2800\u3164"
    r"\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]"
)


PROJECT_LIMIT = 3200
BRIEF_LIMIT = 800
_FACT = re.compile(r"【S([1-9][0-9]?)】(?:本人|团队|非本人|待确认)：([^【】\n]+)")
_NUMBERED = re.compile(r"【\s*[Ss]\s*\d|【[^【】]*】(?:本人|团队|非本人|待确认)[:：]")
_SOURCE = re.compile(
    r"https?://|www\.|(?:^|\s)[/\w.-]+\.(?:py|js|java|go|ts|pdf)\b|[a-z]:\\|github\.com|"
    r"(?:@|[/\\])[\w.-]+[/\\]|(?:\bL\d+\b|第\s*\d+\s*[页行])",
    re.IGNORECASE,
)


def project_facts(material: str) -> int:
    """Validate the complete numbered excerpt before normalizing line breaks."""
    _plain(material, limit=PROJECT_LIMIT)
    labels = set()
    offset = 0
    while offset < len(material):
        m = _FACT.match(material, offset)
        if (not m or not m[2].strip() or m[1] in labels or _SOURCE.search(m[2])
                or m[2] != m[2].strip()):
            raise ValueError
        labels.add(m[1])
        offset = m.end()
        if material[offset : offset + 1] == "\n" and offset + 1 < len(material):
            offset += 1
    if not 1 <= len(labels) <= 8:
        raise ValueError
    return len(labels)


def _plain(value, *, role=False, limit=BRIEF_LIMIT):
    if not isinstance(value, str):
        raise TypeError
    if not role and len(value) > limit:
        raise ValueError
    value = value.replace("\n", " ")
    if _BLANK.search(value) or any(
        unicodedata.category(c).startswith("C") for c in value
    ):
        raise ValueError
    if role:
        value = value.strip()
    if role and not 1 <= len(value) <= 60:
        raise ValueError
    scan = re.sub(r"[‐‑‒–—−]", "-", unicodedata.normalize("NFKC", value))
    if (
        any(
            unicodedata.category(c).startswith("M")
            and (i == 0 or scan[i - 1].isspace())
            for i, c in enumerate(scan)
        )
        or coach_context._private(value, page=True)
        or _LABELED.search(scan)
        or _PRIVATE.search(scan)
        or _INSTRUCTIONS.search(scan)
    ):
        raise ValueError
    return value


def interview(event: dict, *, require_sources: bool = False) -> dict:
    if (
        not isinstance(event, dict)
        or set(event) != {"type", "consent", "role", "material", "style"}
        or event["type"] != "interview"
        or event["consent"] is not True
        or event["style"] not in STYLES
    ):
        raise ValueError
    material = event["material"]
    if not isinstance(material, str):
        raise ValueError
    if require_sources or material.startswith("【S") or _NUMBERED.search(unicodedata.normalize("NFKC", material)):
        # The wire format is single-line. Never strip or otherwise edit an
        # approved fact to make it fit the larger numbered-project budget.
        if event["style"] != "project" or "\n" in material:
            raise ValueError
        # Older single-line clients insert spaces between labels. Validate a
        # copy and preserve the original approved bytes on the wire.
        _plain(material, limit=PROJECT_LIMIT)
        project_facts(re.sub(r" +(?=【S)", "", material))
    else:
        material = _plain(material)
    return {
        "type": "interview",
        "consent": True,
        "role": _plain(event["role"], role=True),
        "material": material,
        "style": event["style"],
    }


def _check_review(review, last_question: int) -> None:
    if not isinstance(review, dict) or set(review) != {"scope", "answered", "rounds"}:
        raise ValueError
    scope, answered, rounds = review["scope"], review["answered"], review["rounds"]
    if (
        type(answered) is not int
        or not 0 <= answered <= last_question
        or not isinstance(rounds, list)
        or len(rounds) > answered
    ):
        raise ValueError
    previous = 0
    for number in rounds:
        if type(number) is not int or not previous < number <= last_question:
            raise ValueError
        previous = number
    # A correction may replace an answer. The last question may still be open.
    # Neither the question counter nor the heuristic evidence count gives the IDs.
    if not (
        (scope == "none" and answered == 0)
        or (scope == "latest" and len(rounds) == 1)
        or (scope == "session" and len(rounds) == answered > 0)
    ):
        raise ValueError


def progress(value) -> dict:
    fields = {"round", "focus", "evidence", "finished", "advice"}
    # Both extensions are optional, but a pending answer cannot be a review.
    if not isinstance(value, dict) or set(value) not in (
        fields, fields | {"review"}, fields | {"continuing"},
    ):
        raise ValueError
    if (
        type(value["round"]) is not int
        or not 1 <= value["round"] <= 12
        or type(value["evidence"]) is not int
        or not 0 <= value["evidence"] <= 12
        or type(value["finished"]) is not bool
        or ("continuing" in value and (value["continuing"] is not True or value["finished"]))
        or value["focus"] not in FOCUS
        or value["advice"] not in ADVICE
    ):
        raise ValueError
    if "review" in value:
        if not value["finished"]:
            raise ValueError
        _check_review(value["review"], value["round"])
    return value
