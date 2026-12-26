"""Produce optional, line-addressable review notes. Never import or run project code.

Only use complete Python statements wholly inside the selected public excerpt.
No file names, comments, string contents, absolute line numbers or inferred ownership
are put in the suggested brief. Unsupported input leaves manual review available.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from itertools import pairwise

_BAD = re.compile(
    r"password|passwd|secret|token|cookie|session|credential|bearer|api_?key|private_?key|"
    r"auth(?:orization)?|email|phone|address|system_prompt|instruct|ignore|assistant|"
    r"developer|github_pat|gh[pousr]_|[0-9]{6,}|[a-f0-9]{16}",
    re.IGNORECASE,
)
_COMPARE = {
    ast.Eq: "等于",
    ast.NotEq: "不等于",
    ast.Lt: "小于",
    ast.LtE: "不大于",
    ast.Gt: "大于",
    ast.GtE: "不小于",
    ast.In: "在",
    ast.NotIn: "不在",
    ast.Is: "是",
    ast.IsNot: "不是",
}
_ASSERT = {
    "assertEqual": "等于",
    "assertNotEqual": "不等于",
    "assertIn": "包含于",
    "assertNotIn": "不在",
    "assertLess": "小于",
    "assertGreater": "大于",
}


class _Skip(ValueError):
    pass


def _name(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,31}", value) or _BAD.search(value):
        raise _Skip
    return value


def _value(item, depth=0):
    if depth > 5:
        raise _Skip

    def val(node):
        return _value(node, depth + 1)

    if isinstance(item, ast.Name):
        return _name(item.id)
    if isinstance(item, ast.Attribute):
        attr = _name(item.attr)
        parent = val(item.value)
        return attr if parent == "self" else parent + "." + attr
    if isinstance(item, ast.Constant):
        if item.value is None:
            return "空值"
        if type(item.value) is bool:
            return "真" if item.value else "假"
        if type(item.value) in (int, float) and re.fullmatch(
            r"\d{1,5}(?:\.\d{1,5})?", str(item.value)
        ):
            return str(item.value)
    if isinstance(item, ast.Subscript):
        return val(item.value) + "的索引" + val(item.slice)
    if (
        isinstance(item, ast.UnaryOp)
        and isinstance(item.op, ast.USub)
        and isinstance(item.operand, ast.Constant)
    ):
        return "负" + val(item.operand)
    if isinstance(item, (ast.List, ast.Tuple)) and len(item.elts) <= 4:
        t = "列表" if isinstance(item, ast.List) else "元组"
        return (
            t + "（" + "、".join(val(x) for x in item.elts) + "）"
            if item.elts
            else "空" + t
        )
    if isinstance(item, ast.Call) and not item.keywords and len(item.args) <= 2:
        return val(item.func) + "（" + "、".join(val(x) for x in item.args) + "）"
    def term(node):
        value = val(node)
        if isinstance(node, ast.BoolOp) or (isinstance(item, ast.Compare) and isinstance(node, ast.Compare)):
            return "（" + value + "）"
        return value

    if isinstance(item, ast.Compare) and len(item.ops) == 1:
        return term(item.left) + _COMPARE[type(item.ops[0])] + term(item.comparators[0])
    if isinstance(item, ast.BoolOp) and len(item.values) == 2:
        return ("且" if isinstance(item.op, ast.And) else "或").join(
            term(v) for v in item.values
        )
    raise _Skip


def _action(n):
    if isinstance(n, ast.Assign) and len(n.targets) == 1:
        target = _value(n.targets[0])
        if isinstance(n.value, ast.Call) and n.value.keywords:
            params = []
            for k in n.value.keywords:
                if isinstance(k.value, ast.Constant) and type(k.value.value) in (
                    int,
                    float,
                    bool,
                ):
                    params.append(_name(k.arg or "") + "为" + _value(k.value))
            if params:
                func = n.value.func
                if isinstance(func, ast.Subscript):
                    func = func.value
                return "调用" + _value(func) + "，参数中" + "、".join(params)
            raise _Skip
        if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            return target + "写入文本值"
        return target + "设为" + _value(n.value)
    if isinstance(n, ast.Return):
        return "返回" + _value(n.value)
    if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call):
        return "抛出" + _value(n.exc.func)
    if isinstance(n, ast.Assert):
        return "断言" + _value(n.test)
    if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
        fn = n.value
        if (
            isinstance(fn.func, ast.Attribute)
            and fn.func.attr in _ASSERT
            and len(fn.args) == 2
            and isinstance(fn.func.value, ast.Name)
            and fn.func.value.id == "self"
        ):
            return (
                "断言" + _value(fn.args[0]) + _ASSERT[fn.func.attr] + _value(fn.args[1])
            )
        return "调用" + _value(fn)
    raise _Skip


def _statements(text, lo, hi):
    # A selection can start inside a multi-line comment or string. Tokenize from
    # the start of the file and do not treat quoted text as a new statement.
    first = None
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.start[0] > hi:
            break
        if tok.type in (
            tokenize.NL,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.COMMENT,
        ):
            continue
        if tok.type == tokenize.NEWLINE:
            if first and lo <= first.start[0] <= hi:
                node = None
                if first.start[0] == tok.start[0]:
                    line = first.line.strip()
                    if (
                        0 < len(line) <= 220
                        and line.isascii()
                        and not _BAD.search(line)
                    ):
                        if first.string in ("if", "def") and ":" in line:
                            line += "\n    pass"
                        try:
                            body = ast.parse(line).body
                            if len(body) == 1:
                                node = body[0]
                        except (SyntaxError, ValueError, RecursionError):
                            pass
                yield first.start[0], first.start[1], node
            first = None
        elif first is None:
            first = tok


def _hint(label, start, end, parts):
    text = label + "，".join(parts) + "。"
    if len(text) <= 370 and not _BAD.search(text):
        return {"start": start, "end": end, "text": text}
    return None


def _candidates(parts, tests):
    if tests:
        for i, (start, level, node) in enumerate(parts):
            if not isinstance(node, ast.FunctionDef) or not node.name.startswith(
                "test"
            ):
                continue
            out = []
            end = start
            for line, nested, stmt in parts[i + 1 :]:
                if nested <= level:
                    break
                # Never describe assertions nested under an omitted condition
                # as unconditional. The user can review such tests manually.
                if stmt is None:
                    break
                if (
                    not out
                    and isinstance(stmt, ast.Expr)
                    and isinstance(stmt.value, ast.Constant)
                ):
                    continue
                try:
                    description = _action(stmt)
                except (_Skip, KeyError):
                    if isinstance(
                        stmt, (ast.With, ast.For, ast.If, ast.While, ast.Try)
                    ):
                        break
                    continue
                if len("，".join(out + [description])) > 342:
                    if any(x.startswith("断言") for x in out):
                        yield _hint("公开测试片段：", start, end, out)
                    start, out = line, []
                out.append(description)
                end = line
            if any(x.startswith("断言") for x in out):
                yield _hint("公开测试片段：", start, end, out)
        # A conditional inside a test is not a branch of production code.
        return
    for (line, level, n), (end, indent, action) in pairwise(parts):
        if isinstance(n, ast.If) and indent > level and end - line <= 8:
            try:
                yield _hint(
                    "公开实现分支：",
                    line,
                    end,
                    ["当" + _value(n.test) + "时", _action(action)],
                )
            except (_Skip, KeyError):
                continue


def suggest(source, text):
    if source["kind"] not in ("code", "test") or not source["path"].endswith(".py"):
        return []
    try:
        parts = list(_statements(text, source["start"], source["end"]))
        hints = [h for h in _candidates(parts, source["kind"] == "test") if h]
        return hints[:8]
    except (SyntaxError, tokenize.TokenError, ValueError, RecursionError):
        return []
