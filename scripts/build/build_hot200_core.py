"""Build the Hot 200 core-code judge catalog: per-problem stubs + signatures.

    python -m scripts.build.build_hot200_core

The stubs let the practice playground present only a ``class Solution`` (or a
design class) skeleton, matching LeetCode's core-code mode; the server wraps the
submitted code with the same adapter used by ``check_native_acm_references``.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build.build_hot200_extra import FENCE, sections  # noqa: E402

OUT = ROOT / "data/acm/hot200-core.json"

# Keep in sync with interview_forge/services/core_judge.py
DESIGNS = {
    244: "WordDistance", 251: "Vector2D", 271: "Codec", 281: "ZigzagIterator",
    288: "ValidWordAbbr", 308: "NumMatrix", 346: "MovingAverage", 348: "TicTacToe",
    353: "SnakeGame", 359: "Logger", 362: "HitCounter", 379: "PhoneDirectory",
    428: "Codec", 431: "Codec", 716: "MaxStack",
}

JAVA_METHOD = re.compile(
    r"(?m)^[ \t]*(?P<mods>(?:(?:public|private|protected|static|final|abstract|synchronized|native|default)[ \t]+)*)"
    r"(?P<ret>[A-Za-z_$][^(){};\n=]*?)[ \t]+(?P<name>[A-Za-z_$][\w$]*)[ \t]*"
    r"\((?P<params>[^()]*)\)[ \t]*(?:throws[ \t]+[\w., \t]+)?\{"
)
JAVA_CTOR = re.compile(
    r"(?m)^[ \t]*(?P<mods>(?:(?:public|private|protected)[ \t]+)*)(?P<name>[A-Z][\w$]*)[ \t]*"
    r"\((?P<params>[^()]*)\)[ \t]*(?:throws[ \t]+[\w., \t]+)?\{"
)
DEFAULT = {"void": "", "boolean": "false", "char": "' '", "byte": "0", "short": "0",
           "int": "0", "long": "0L", "float": "0.0f", "double": "0.0"}
CONTROL = {"if", "else", "for", "while", "switch", "catch", "return", "new", "do", "try",
           "case", "default", "throw", "record", "class", "interface", "enum"}


def py_signature(func: ast.FunctionDef) -> str:
    parts = []
    args = func.args
    positional = [*args.posonlyargs, *args.args]
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    for arg, default in zip(positional, defaults):
        name = arg.arg
        if name == "self" and not parts:
            parts.append(name)
            continue
        parts.append(name)
    if args.vararg:
        parts.append("*" + args.vararg.arg)
    for arg in args.kwonlyargs:
        parts.append(arg.arg)
    if args.kwarg:
        parts.append("**" + args.kwarg.arg)
    return ", ".join(parts)


def python_stub(code: str, class_name: str) -> str:
    tree = ast.parse(code)
    cls = next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == class_name), None)
    if cls is None:
        raise ValueError(f"Python 缺少 class {class_name}")
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)]
    if class_name == "Solution":
        public = [m for m in methods if not m.name.startswith("_")]
        target = public[0] if public else methods[0]
        lines = ["class Solution:", f"    def {target.name}({py_signature(target)}):",
                 "        # TODO: 在这里实现", "        pass"]
        return "\n".join(lines) + "\n"
    lines = [f"class {class_name}:"]
    body_written = False
    for m in methods:
        if not (m.name == "__init__" or not m.name.startswith("_")):
            continue
        body_written = True
        lines.append(f"    def {m.name}({py_signature(m)}):")
        lines.append("        # TODO: 在这里实现")
        lines.append("        pass")
    if not body_written:
        lines.append("    pass")
    return "\n".join(lines) + "\n"


def java_default(ret: str) -> str:
    ret = re.sub(r"\s+", "", ret)
    if ret in DEFAULT:
        return DEFAULT[ret]
    return "null"


def norm(params: str) -> str:
    return re.sub(r"\s+", " ", params).strip()


def java_stub(code: str, class_name: str) -> str:
    # Isolate the published class body.
    found = re.search(rf"\bclass\s+{re.escape(class_name)}\b[^{{]*\{{", code)
    if not found:
        raise ValueError(f"Java 缺少 class {class_name}")
    start = found.end()
    depth, i = 1, start
    while i < len(code) and depth:
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
        i += 1
    body = code[start:i - 1]
    lines = ["import java.util.*;", "", f"class {class_name} {{"]
    seen = set()
    if class_name != "Solution":
        for m in JAVA_CTOR.finditer(body):
            if m.group("name") != class_name:
                continue
            if "public" not in m.group("mods"):
                continue
            sig = f"{m.group('mods')}{m.group('name')}({norm(m.group('params'))})".strip()
            if sig in seen:
                continue
            seen.add(sig)
            lines += [f"    {sig} {{", "        // TODO: 初始化", "    }", ""]
    candidates = []
    for m in JAVA_METHOD.finditer(body):
        ret = m.group("ret").strip()
        name = m.group("name")
        if name in CONTROL or ret in CONTROL:
            continue
        if name == class_name or "public" not in m.group("mods"):
            continue
        if name in {"main", "toString", "equals", "hashCode"} and class_name == "Solution":
            continue
        if re.search(r"\b(record|class|interface|enum)\b", ret):
            continue
        candidates.append((ret, name, m.group("params"), m.group("mods")))
    if class_name == "Solution" and candidates:
        candidates = candidates[:1]
    for ret, name, params, mods in candidates:
        sig = f"{mods}{ret} {name}({norm(params)})".strip()
        if sig in seen:
            continue
        seen.add(sig)
        lines.append(f"    {sig} {{")
        lines.append("        // TODO: 在这里实现")
        if DEFAULT.get(re.sub(r"\s+", "", ret), "null"):
            lines.append(f"        return {java_default(ret)};")
        lines += ["    }", ""]
    while lines and lines[-1] == "":
        lines.pop()
    lines.append("}")
    return "\n".join(lines) + "\n"


def build():
    entries = json.loads((ROOT / "data/acm/hot200-extra.json").read_text(encoding="utf-8"))
    rows = []
    errors = []
    for entry in entries:
        pid = int(entry["id"].split("-")[1])
        class_name = DESIGNS.get(pid, "Solution")
        path = ROOT / f"books/hot200-extra/solutions/{pid}.md"
        parts = sections(path.read_text(encoding="utf-8-sig"))
        py_code = FENCE.search(parts["Python"])[2]
        java_code = FENCE.search(parts["Java"])[2]
        try:
            stub_py = python_stub(py_code, class_name)
            stub_java = java_stub(java_code, class_name)
        except Exception as exc:  # noqa: BLE001
            errors.append((pid, repr(exc)))
            continue
        # A signature hint for the UI.
        if class_name == "Solution":
            tree = ast.parse(py_code)
            cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "Solution")
            target = next(m for m in cls.body if isinstance(m, ast.FunctionDef) and not m.name.startswith("_"))
            method = target.name
            signature = f"{method}({py_signature(target).replace('self, ', '').replace('self', '')})"
        else:
            method = ""
            signature = class_name
        rows.append({
            "id": entry["id"], "title": entry["title"], "number": pid,
            "class_name": class_name, "method": method, "signature": signature,
            "stub_python": stub_py, "stub_java": stub_java,
        })
    if errors:
        raise SystemExit(f"stub 生成失败: {errors}")
    if len(rows) != 100:
        raise SystemExit(f"expected 100 problems, got {len(rows)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} core-mode problems to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
