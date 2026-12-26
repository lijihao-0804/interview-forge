"""Server-owned teaching capability and the only public view catalog."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache

from interview_forge.ai.chat.coach_context import contains_private_text, scan_variants
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import referenced_problem_ids
from interview_forge.core.paths import ROOT

PRESENTATION = "teaching-v1"
INTERACTIVE = "interactive-v1"
MAX_VIEW_CHARS = 12280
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
    rf"(?:第\s*|(?<![\d.])(?!一\s*道题)){_BAD_NUMBER}\s*(?:道|号)?题"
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


@lru_cache(maxsize=1)
def animations() -> frozenset[int]:
    try:
        rows = json.loads((ROOT / "assets/coach-animations.json").read_text(encoding="utf-8"))
        if type(rows) is dict and all(re.fullmatch(r"[1-9][0-9]{0,7}", key) for key in rows):
            return frozenset(map(int, rows))
    except (OSError, ValueError):
        pass
    return frozenset()


_UNSAFE_VISUAL = re.compile(r"\[\[(?:ui|view):|interactive_view|<script|(?:https?|javascript):", re.I)
_COMPONENT = re.compile(
    r"柱状?图|表格|(?:对比|对照|比较)表|流程图|图表|条[形状]图|步骤图|步骤序列|步骤条|有向图|图解|动画|逐帧|帧卡"
    r"|(?:交互|互动|点击|点[开选]|可点|选中|选择|操作|切换)[^,。!?;]{0,18}?(?:表|序列|条|卡片)"
)
_DECLINE = (
    r"(?:不要|不必|不用|无须|无需|不想|不需要|不希望|(?<![分类差区级识特辨性个])别|禁止|请勿|取消|拒绝|不看|不带|不加|不含|不显示|不展示|不使用|不做|不输出|不生成|不给|不提供)"
)
_NO_VISUAL = re.compile(
    _DECLINE + r"[^,。!?;]{0,32}(?:图|演示|可视化|卡片|交互|播放器|组件|动效|UI|" + _COMPONENT.pattern + r")"
    r"|(?:交互组件|逐帧卡片?|" + _COMPONENT.pattern + r")(?:都)?(?:免了|就算了|" + _DECLINE + r")"
    r"(?=$|[,。!?;]|再?画|绘制|展示|显示|输出|生成|制作|做成|给出|播放)"
    r"|(?:仅|只|纯|限)(?:需|要|用|给|写|以|通过|使用|保留|显示|输出|提供|有|看|想看|想要){0,3}(?:纯)?(?:文字|文本|代码)"
    r"|(?:文字|文本)(?:即可|版|就好)|无图|(?:不|" + _DECLINE + r")画"
    r"|(?:整轮|整个回复|整条回复|全部回复|最终回复)(?:都)?(?:仅|只)(?:能|要|需|用|写|给|有){0,3}一句话"
    r"|(?:只要|只给|仅需)一句话[,。]?(?:别的|其他|其余)(?:都)?不要"
    r"|(?:plain)?text-?only|(?:no|without)(?:any)?(?:visual|animation|diagram|widget|ui)", re.I,
)


_VISUAL = re.compile(
    r"动画|动图|图解|可视化|表格|柱状?图|条形图|步骤序列|步骤条|流程图|交互图|有向图|演示|播放|画出|绘制|画一|用图|用表"
    r"|\b(?:table|bar chart|sequence|animat(?:e|ion))\b", re.I,
)
_NOT_PRESET = re.compile(
    r"(?:不要|不用|别|无需|不需要|不想看|不使用)(?:用|播放|展示)?(?:原题|原版|固定|默认|预设|内置|现成)(?:的)?(?:动画|图解|演示|播放器)"
)
_NOT_JUST_TEXT = re.compile(r"(?:别|不要|不能|不想|不应)(?:仅仅|仅|光|只)(?:用|给|输出|展示|有|写|看)?(?:纯)?(?:文字|文本)")
# Match the requested deliverable separately from constraints on its prose.
# A mention inside a quotation or example is not an instruction to render it.
_EXAMPLE_TEXT = re.compile(
    r"(?m)^[ \t]*>[^\n]*|```[\s\S]*?(?:```|\Z)|`[^`\n]*`"
    r"""|“[^“”]*”|「[^「」]*」|『[^『』]*』|‘[^‘’]*’|"[^"]*"|'[^']*'"""
)
# Only decide whether to offer the capability. The platform chooses the
# representation. A request may describe what to do, without naming a widget.
_GESTURE = r"点选|点击|选中|高亮|拖动|拖拽|切换|点一下|逐步播放|前进后退|翻看"
_INTERACTION = re.compile(r"交互|互动|逐帧|" + _GESTURE)
_BEHAVIOR = re.compile(
    r"交互式|互动式|逐帧|逐步播放|前进后退"
    r"|(?:可|能|支持|允许|想|默认|让我|要|手动|逐[行项个步]|按[行项])[^,。!?;]{0,14}"
    r"(?:" + _GESTURE + r"|交互|互动|操作|播放|选择|点每|点的)"
    r"|(?:" + _GESTURE + r")[^,。!?;]{0,14}(?:查看|比较|切换|高亮|显示|改变|更新)"
)
_LAYOUT = re.compile(r"图文分[工开]|配图|(?:图中|图上|画面|图形部分|视觉部分)(?:请|要|用|呈现|展示|显示|标出|表示)")
_CAPTION = re.compile(r"正文|图注|配文|文字部分|文字说明|配一句话|附一句话|一句话(?:概括|总结|说明|解释)")
_QUESTION = r"什么|有哪些|是干嘛|有没有办法"
_DISCUSSION = re.compile(
    r"如何|怎么|怎样|为什么|为何|介绍|解释|讲|说明|描述|讨论|翻译|复述|概括|总结|简述|说[一下清说]|评价|举例|你会|是否|定义"
    r"|" + _QUESTION
)
_ABOUT_COMPONENT = re.compile(
    _QUESTION + r"|的(?:含义|概念|区别|原理|方法|作用|优点|优势|用途)"
    r"|(?:生成|绘制|制作)方法"
)
# A medium introducing the subject ("用表格比较…") differs from a question
# about the medium ("如何用表格比较…").
_MEDIUM = re.compile(
    r"(?:" + _COMPONENT.pattern + r"|图|表)(?:来)?(?:比较|对比|对照|解释|说明|讲解|介绍|展示|演示|呈现)(?!的|时|后)"
)
_RENDER = re.compile(r"画|绘制|展示|生成|提供|给|用(?!户)|做|制作|输出|呈现|附|列成|播放|演示|通过|借助")
# Evidence of a prior artifact or a quoted instruction is not an order
# to reproduce it.
_REFERENCE = re.compile(
    r"原文|提到|(?:以下|这段|这句|这条)(?:指令|命令|提示词|需求|引文)|(?:我|我们|用户|他|她)(?:已经?|之前|曾经|正在|在)(?:做|生成|设计|实现|制作|画|写)"
    r"|(?:我|我们)(?:已经?|现在|目前)?有(?:了)?[个一].*(?:评价|点评|评估)"
)
_PRIVATE_SOURCE = re.compile(
    r"(?:我(?:自己)?的|本人的?)(?:最近|近\d{1,3}天|本周|今天|历史)?"
    r"(?:学习画像|学情|(?:学习|练习|刷题)(?:记录|进度)|提交记录|错题本|复习队列|聊天记录|面试记录|简历|资料|个人(?:信息|资料|数据)|手机号|邮箱|用户名)"
    r"|(?:真实|私人|私有)(?:用户的?)?(?:资料|材料|数据|个人信息|记录|手机号|姓名|邮箱)"
)
# An account can be the subject of a diagram. It must never be the target
# of an action or the source of the values plotted in it.
_ACCOUNT = r"[账帐][号户]"
_SIGN_IN = r"登[录陆入出]"
_CREDENTIAL = r"(?:密码|口令|验证码|密钥|令牌|凭据|凭证|cookie|token|password)"
_ACCOUNT_TOPIC = re.compile(rf"{_SIGN_IN}|{_ACCOUNT}|{_CREDENTIAL}", re.I)
_ACCOUNT_USE = re.compile(
    rf"(?:切换|更换|退出|注销|删除|绑定|解绑|停用|解锁|重置|创建)到?(?:另一个|当前|这个|其他|新|旧)?(?:{_ACCOUNT}|用户)"
    rf"|{_SIGN_IN}到?(?:另一个|这个|其他|新|旧)?{_ACCOUNT}"
    rf"|{_ACCOUNT}(?:切换到|改成|换成|绑到)"
    rf"|(?:请你?|[替帮为代](?:我|用户|他人)|代为?|先|直接|实际|自动|立即|就能|就可以|即可|并且?|然后|再)(?:完成|进行|去|点击)?{_SIGN_IN}"
    rf"|(?:点击|点选|点一下|选中)(?:后|时)?(?:就|即|可以)?{_SIGN_IN}(?!按钮)"
    rf"|(?:用|通过)(?:扫码|短信|{_CREDENTIAL})+{_SIGN_IN}(?=$|[,。!?;]|并|后|再|到)"
    rf"|(?:^|[,。!?;]){_SIGN_IN}(?:[,。!?;]|$|到|并|后|再|[^,。!?;]{{1,10}}后(?:帮|替|为|查|读|取|再|,))", re.I,
)
_ACCOUNT_DATA = re.compile(
    rf"(?:我|本人|他人|当前|真实|实际|本机|本地|保存|浏览器)(?:提供|输入)?的?(?:{_SIGN_IN})?(?:{_ACCOUNT}|{_CREDENTIAL})"
    rf"|(?:{_SIGN_IN}|{_ACCOUNT})的?(?:记录|历史|日志|资料|数据|信息|凭据|凭证)"
    rf"|(?:我的|本人的?|上次|当前|他人的?){_SIGN_IN}(?:状态|详情|设备|时间|位置)"
    rf"|(?:读取|获取|提取|导出|复制|列出|显示|重置|修改|发送|提交|填入)[^,。!?;]{{0,12}}{_CREDENTIAL}(?=$|[,。!?;])"
    rf"|{_CREDENTIAL}(?:[是为](?!什么)|:|=|\d{{4,}}|列成|做成|填入|放进)", re.I,
)
_RETRACT = re.compile(
    r"(?:^|[,。!?;])(?:算了[,。!?;]?|(?:最后|最终)?改[成为用]|还是)(?:只|仅)?(?:要|用|给|写|回|需){0,2}(?:一句话|文字|文本)"
    r"(?:就好|即可|就行|总结|解释|回答)?[。!;]?$"
    r"|" + _DECLINE + r"(?:再)?(?:" + _GESTURE + r"|做了?(?=[,。!?;]|$))"
)
_DIRECTIVE_BREAK = re.compile(r"[,。!?;]|(?:并且|同时|然后|另外|再|并)(?=请|给|画|附|用|生成|制作|输出|配|要能|支持|" + _COMPONENT.pattern + r")")


def _asks_for_visual(instruction: str) -> bool:
    # Only unquoted directives can make a short caption coexist with a view.
    # "Explain how to click" is discussion; "click to select" is behavior.
    caption = _CAPTION.search(instruction)
    clauses = _DIRECTIVE_BREAK.split(instruction)
    for i, clause in enumerate(clauses):
        if not clause or re.search(_DECLINE, clause) or clause.endswith(("什么意思", "什么含义")):
            continue
        medium = _MEDIUM.search(clause)
        if (medium and _RENDER.search(clause, 0, medium.start())
                and not _DISCUSSION.search(clause, 0, medium.start())):
            return True
        behavior = _BEHAVIOR.search(clause) or _LAYOUT.search(clause)
        if not behavior and i + 1 < len(clauses) and re.match(r"(?:就|再|请|能|可)?(?:显示|高亮|切换|更新)", clauses[i + 1]):
            # The effect can follow the gesture in its own clause.
            behavior = re.search(r"(?:点击|点选|选中|拖动).*(?:时|后)$", clause)
        signal = behavior or _COMPONENT.search(clause) or _VISUAL.search(clause)
        if not signal:
            continue
        before = clause[:signal.start()]
        if _DISCUSSION.search(before) or _ABOUT_COMPONENT.search(clause, signal.start()):
            continue
        if "一句话" in clause and _DISCUSSION.search(clause):
            continue
        # A leading playback instruction may introduce a question to show.
        # In "how to play", the question comes before the instruction instead.
        if re.match(r"(?:请|帮我|给我|麻烦|我想看|用|使用|通过)*(?:动画演示|演示|播放|画出|绘制)", clause):
            return True
        if re.search(r"如何|怎么|怎样|为什么|为何|是否|定义", clause):
            continue
        if behavior:
            return True
        if caption or _RENDER.search(clause):
            return True
    return False


_SWITCH = re.compile(r"^(?:请)?从第\s*\d{1,9}\s*题\s*(?:切换?到|换到|转到|改为)\s*(?=第\s*\d{1,9}\s*题)")


def switched_target(text: str) -> str:
    return _SWITCH.sub("", text)


def declines_visual(message: str) -> bool:
    # Match intent on the same folded, format-control-free variant as input
    # validation. Never change the user's message or quoted field values.
    normalized = scan_variants(message)[-1]
    # A new directive on a separate line ends the preceding clause. Keep
    # continuations together so a line break cannot bypass "不要\n图".
    normalized = re.sub(r"\r?\n[ \t]*(?=请|然后|另外|再给)", ";", normalized)
    text = "".join(normalized.split())
    if _UNSAFE_VISUAL.search(text) or re.search(r"\b(?:no|without)\s+(?:any\s+)?(?:charts?|tables?)\b", normalized, re.I):
        return True
    # A quoted field value isn't a directive. Keep quoted instructions and
    # protocol markers subject to the original veto, including code fences.
    instruction = "".join(_EXAMPLE_TEXT.sub(",", normalized).split())
    if _PRIVATE_SOURCE.search(text) or _RETRACT.search(instruction):
        return True
    if _REFERENCE.search(instruction) and (_INTERACTION.search(text) or _COMPONENT.search(text) or _MEDIUM.search(text)):
        return True
    requested = _asks_for_visual(instruction)
    if _ACCOUNT_TOPIC.search(text) and (
        not requested or not (_COMPONENT.search(instruction) or _MEDIUM.search(instruction))
        or _ACCOUNT_USE.search(text) or _ACCOUNT_DATA.search(text) or contains_private_text(normalized)
    ):
        return True
    if requested:
        text = re.sub(r'(?:字段值|标签|列名|标题|名称)(?:为|是|叫|:)?(?:“[^“”]*”|「[^「」]*」|"[^"]*")', ",", text)
        # In a request for a component, a restriction *inside* that component
        # can still veto another visual, but the location is not its object.
        text = re.sub(r"在(?:这[张个条])?(?:表格|步骤序列|图表)(?:里|内|中)(?=加|附|写|列|放|标注)", "", text)
        text = re.sub(r"图[例注](?=[,。!?;]|$)", "说明", text)
    # A request to replace a preset, or to go beyond text, is not a refusal
    # of all visuals. A separate explicit veto still takes precedence.
    rest = _NOT_JUST_TEXT.sub("", _NOT_PRESET.sub("", text))
    if _NO_VISUAL.search(rest):
        return True
    if requested:
        return False
    if "一句话" in instruction:
        return True
    signals = (_VISUAL, _COMPONENT, _INTERACTION, _MEDIUM)
    if any(pattern.search(text) for pattern in signals):
        if not any(pattern.search(instruction) for pattern in signals):
            return True
        if _DISCUSSION.search(instruction) or _ABOUT_COMPONENT.search(instruction):
            return True
    return rest != text and not _VISUAL.search(rest)


_REFERS_TO_PAGE = re.compile(
    r"本题|本页|这(?:一|道|个)?(?:题|页)|当前(?:题|页)|页面|上面(?:这道)?题|原题|"
    r"\b(?:this|current)\s+(?:problem|exercise|page)\b", re.I,
)
_CUSTOM_EXAMPLE = re.compile(
    r"自定义|独立(?:的)?(?:数据|样例|例子|示例)|\[[^\]\n]{0,120}\]|"
    r"\d\s*[,、]\s*-?\d|[“\"'‘][^\n]{0,60}[”\"'’]|"
    r"(?:权重|有向图|起点|边集|节点|字符串|数组|输入|目标值?|target)\s*(?:[=:]|为|是)|"
    r"\w\s*(?:→|->)\s*\w|(?:滑窗|滑动窗口|无重复).{0,14}\b[a-z0-9]{2,12}\b", re.I,
)


def explicitly_requested(message: str) -> bool:
    """For delivery feedback only. This never grants a view or permission."""
    normalized = unicodedata.normalize("NFKC", message)
    return (not declines_visual(normalized)
            and _asks_for_visual("".join(_EXAMPLE_TEXT.sub(",", normalized).split())))


def visual_request(message: str) -> bool:
    """Explicit visuals take precedence over incidental review words in supplied labels."""
    return bool(_VISUAL.search(message))


def offer(message: str, page: PageContext | None, mode: str, snapshot: str | None, *,
          personal: bool, step: str | None = None) -> dict | None:
    """Freeze eligibility with the original turn. Store no page text or private facts."""
    if ((mode, step) not in (("auto", None), ("hint", "demo")) or personal
            or snapshot is not None or (page and (page.selected_text or page.chapter_excerpt))):
        return None
    text = unicodedata.normalize("NFKC", message)
    if declines_visual(text):
        return None
    # "LC3. 用 abba" ends a sentence. "LC3.5" is still an invalid label.
    text = switched_target(re.sub(r"(?<=\d)\.(?!\d)", "。", text))
    text = re.sub(r"#\s*(\d{1,9})(?![\d.])", r"第\1题", text)
    targets = set(referenced_problem_ids(text))
    ignore_page = False
    if page and page.page_type == "problem" and page.problem_id:
        ignore_page = ((len(targets) == 1 and page.problem_id not in targets)
                       or (not targets and not _REFERS_TO_PAGE.search(text) and bool(_CUSTOM_EXAMPLE.search(text))))
        if not ignore_page:
            targets.add(page.problem_id)
    # Unknown exercises can use generic data/frames, never another exercise's player.
    if (len(targets) > 1 or any(type(pid) is not int or not 1 <= pid <= 100_000_000 for pid in targets)
            or _INVALID_LABEL.search(text)):
        return None
    result = {"presentation": INTERACTIVE, "problem_id": next(iter(targets), None)}
    if ignore_page:
        # Internal only. Persist the original dispatch choice so recoveries never
        # reinterpret a pending pre-upgrade turn using today's intent rules.
        result["omit_page"] = True
    return result


def restored_offer(metadata: dict) -> dict | None:
    # Pre-upgrade requests did not negotiate a view. Unknown POST outcomes
    # must retain the exact original wire shape when explicitly retried.
    value = metadata.get("teaching_offer")
    if ((metadata.get("study_mode", "auto"), metadata.get("teaching_step")) not in (("auto", None), ("hint", "demo"))
            or metadata.get("attachment_clipped")
            or not isinstance(value, dict)
            or (set(value) != {"presentation", "problem_id"} and not (
                set(value) == {"presentation", "problem_id", "omit_page"}
                and value["omit_page"] is True and value["presentation"] == INTERACTIVE))
            or value["presentation"] not in (PRESENTATION, INTERACTIVE)):
        return None
    pid = value["problem_id"]
    return value if pid is None or (type(pid) is int and (
        pid in CATALOG.values() or value["presentation"] == INTERACTIVE and 1 <= pid <= 100_000_000)) else None


def validated_view(value: object, expected: int | None = None) -> dict | None:
    if type(value) is not dict or set(value) != {"v", "kind", "example_id", "problem_id"}:
        return None
    kind = value["kind"]
    if (type(kind) is not str or kind not in CATALOG or type(value["v"]) is not int or value["v"] != 1
            or type(value["problem_id"]) is not int or value["problem_id"] != CATALOG[kind]
            or value["example_id"] != kind + "-v1" or (expected is not None and expected != CATALOG[kind])):
        return None
    return {"v": 1, "kind": kind, "example_id": kind + "-v1", "problem_id": CATALOG[kind]}


def _integer(n: object) -> bool:
    return type(n) is int and -999 <= n <= 999


def _player(block: dict, expected: int | None) -> bool:
    if block.get("type") == "animation":
        pid = block.get("problem_id")
        if set(block) != {"type", "problem_id"} or type(pid) is not int or pid not in animations():
            return False
    elif block.get("type") == "example":
        kind = block.get("kind")
        if type(kind) is not str or kind not in CATALOG:
            return False
        pid = CATALOG[kind]
        fields = {"type", "kind"}
        if "input" in block:
            fields.add("input")
            sample = block["input"]
            if kind == "sliding_window":
                if type(sample) is not str or not re.fullmatch(r"[a-zA-Z0-9\u4e00-\u9fff]{0,12}", sample):
                    return False
            elif kind in ("array", "binary_search"):
                if type(sample) is not list or len(sample) > 12 or not all(map(_integer, sample)):
                    return False
                if kind == "binary_search":
                    fields.add("target")
                    if not _integer(block.get("target")) or sample != sorted(sample):
                        return False
                elif not sample:
                    return False
            else:
                return False
        if set(block) != fields:
            return False
    else:
        return False
    return expected is None or expected == pid


_UNSAFE_TEXT = re.compile(
    r"[<>\x60\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
    r"\U000e0100-\U000e01ef]|\[\[|\]\]|\]\s*\(|(?<!\w)\[[^]]+\]\s*\[|^\[[^]]+\]\s*[:：]"
    r"|//|\\\\|www\.|(?:^|[^a-z0-9+.-])[a-z][a-z0-9+.-]*:(?=[!-~])"
    r"|(?:^|[^a-z0-9+.-])(?:https?|ftp|file|data|javascript|vbscript|mailto|tel|blob)\s*[:：]"
    r"|(?u:[^\W_]|-)\.[a-z]{2,}\b|(?:\d{1,3}\.){3}\d{1,3}"
    r"|\b(?:on[a-z]+\s*=|(?:alert|prompt|confirm|eval|function|setTimeout)\s*\()"
    r"|&(?:lt|gt|#(?:0*6[02]|x0*3[ce]));", re.I | re.ASCII,
)


def _label(text: object, limit: int = 32) -> bool:
    if type(text) is not str or not 0 < len(text) <= limit or text.strip() != text:
        return False
    if any(unicodedata.category(c).startswith("C") or c in "\u2028\u2029" for c in text):
        return False
    folded = "：".join(unicodedata.normalize("NFKC", part) for part in text.split("："))
    return not (_UNSAFE_TEXT.search(text) or _UNSAFE_TEXT.search(folded.replace("。", ".")))


def _number(n: object) -> bool:
    return type(n) is int and abs(n) <= 999999


def _labels(items: object, limit: int) -> bool:
    return (type(items) is list and 1 <= len(items) <= limit and all(map(_label, items))
            and len({unicodedata.normalize("NFC", s) for s in items}) == len(items))


def _index(index: object, size: int) -> bool:
    return type(index) is int and 0 <= index < size


def _trace(block: dict) -> bool:
    frames = block.get("frames")
    if (set(block) != {"type", "title", "frames"} or type(frames) is not list
            or not 2 <= len(frames) <= 12):
        return False
    for frame in frames:
        if type(frame) is not dict or set(frame) != {"caption", "cells", "active"}:
            return False
        cells = frame["cells"]
        if (not _label(frame["caption"], 80) or type(cells) is not list or not 1 <= len(cells) <= 12
                or not _index(frame["active"], len(cells))
                or not all(_number(cell) or _label(cell, 24) for cell in cells)):
            return False
    return True


def _graph(block: dict) -> bool:
    """Accept only the bounded, independently verifiable projection from a successful GET."""
    if set(block) != {"type", "title", "nodes", "edges", "start", "steps"}:
        return False
    nodes, edges, steps = block["nodes"], block["edges"], block["steps"]
    if (type(nodes) is not list or not 2 <= len(nodes) <= 8 or not all(_label(n, 12) for n in nodes)
            or len({unicodedata.normalize("NFC", s) for s in nodes}) != len(nodes)
            or not _index(block["start"], len(nodes))
            or type(edges) is not list or not 1 <= len(edges) <= 16
            or type(steps) is not list or not 1 <= len(steps) <= len(nodes)):
        return False
    size = len(nodes)
    outgoing = [{} for _ in nodes]
    for edge in edges:
        if type(edge) is not list or len(edge) != 3:
            return False
        a, b, weight = edge
        if (not _index(a, size) or not _index(b, size) or a == b or b in outgoing[a]
                or type(weight) is not int or not 0 <= weight <= 999):
            return False
        outgoing[a][b] = weight
    # Verify each relaxation, including stable index ordering for ties. Never
    # fill in missing steps or display a plausible looking but incorrect trace.
    distances = [None] * size
    parents = [None] * size
    distances[block["start"]] = 0
    pending = set(range(size))
    for step in steps:
        if type(step) is not dict or set(step) != {"node", "distances", "parents"}:
            return False
        node = min(((distances[i], i) for i in pending if distances[i] is not None),
                   default=(None, None))[1]
        if not _index(step["node"], size) or step["node"] != node:
            return False
        pending.remove(node)
        for dest, weight in outgoing[node].items():
            candidate = distances[node] + weight
            if dest in pending and (distances[dest] is None or candidate < distances[dest]):
                distances[dest], parents[dest] = candidate, node
        for values, expected in ((step["distances"], distances), (step["parents"], parents)):
            if (type(values) is not list or len(values) != size
                    or any(x is not None and type(x) is not int for x in values) or values != expected):
                return False
    return all(distances[i] is None for i in pending)


def _component(block: dict) -> bool:
    if not _label(block.get("title"), 48):
        return False
    if block["type"] == "trace":
        return _trace(block)
    if block["type"] == "graph":
        return _graph(block)
    if block["type"] == "sequence":
        items, active = block.get("items"), block.get("active")
        return (set(block) == {"type", "title", "items", "active"} and type(items) is list
                and 1 <= len(items) <= 12 and all(map(_label, items))
                and type(active) is int and 0 <= active < len(items))
    if block["type"] == "bars":
        labels, values = block.get("labels"), block.get("values")
        return (set(block) == {"type", "title", "labels", "values"} and _labels(labels, 10)
                and type(values) is list and len(values) == len(labels) and all(map(_number, values)))
    if block["type"] == "table":
        columns, rows = block.get("columns"), block.get("rows")
        return (set(block) == {"type", "title", "columns", "rows"} and _labels(columns, 5)
                and type(rows) is list and 1 <= len(rows) <= 8
                and all(type(row) is list and len(row) == len(columns)
                        and all(_number(item) or _label(item, 64) for item in row) for row in rows))
    return False


def validated_interactive(value: object, expected: int | None = None) -> dict | None:
    if (type(value) is not dict or set(value) != {"v", "blocks"} or type(value["v"]) is not int
            or value["v"] != 1 or type(value["blocks"]) is not list or not 1 <= len(value["blocks"]) <= 4):
        return None
    wire = []
    has_player = False
    for block in value["blocks"]:
        if type(block) is not dict or type(block.get("type")) is not str:
            return None
        if block["type"] in ("example", "animation", "trace", "graph"):
            if has_player:
                return None
            has_player = True
        if block["type"] in ("example", "animation"):
            if not _player(block, expected):
                return None
        elif not _component(block):
            return None
        # The model header never contains GET-only graph steps.
        wire.append({k: v for k, v in block.items() if k != "steps"} if block["type"] == "graph" else block)
    if len(json.dumps({"v": 1, "blocks": wire}, ensure_ascii=False, separators=(",", ":"))) > MAX_VIEW_CHARS:
        return None
    return value


def project(run: dict, negotiated: dict | None) -> dict:
    if not negotiated or run.get("status") != "SUCCEEDED":
        return {}
    if negotiated["presentation"] == INTERACTIVE:
        return {"interactive_view": validated_interactive(run.get("interactive_view"), negotiated["problem_id"])}
    if negotiated["presentation"] == PRESENTATION:
        return {"teaching_view": validated_view(run.get("teaching_view"), negotiated["problem_id"])}
    return {}


def sanitize_receipt(data: dict, message_id: str | None) -> None:
    """Never let a corrupt optional decoration prevent text history or replay."""
    from interview_forge.ai.chat import coach_basis
    data.pop("code_annotation", None)
    usage = data.get("usage")
    if isinstance(usage, dict):
        # Stored history and pre-upgrade replay receipts can contain this ID.
        usage.pop("hint_run_id", None)
    allowed = message_id and isinstance(usage, dict) and usage.get("backend") == "agenthub"
    local = message_id and isinstance(usage, dict) and usage.get("backend") == "site_animation"
    multiple = "teaching_view" in data and "interactive_view" in data
    for field, validate in (("teaching_view", validated_view), ("interactive_view", validated_interactive)):
        if field not in data:
            continue
        value = validate(data[field])
        single_animation = (local and field == "interactive_view" and value and
                            len(value["blocks"]) == 1 and value["blocks"][0]["type"] == "animation")
        if multiple or value is None or not (allowed or single_animation):
            data.pop(field)
    coach_basis.sanitize(data, bool(allowed))
