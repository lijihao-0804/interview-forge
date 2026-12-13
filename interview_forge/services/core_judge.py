"""Core-code judge support.

The LeetCode-style experience presents only a function/class skeleton and the
public examples; the user never writes stdin parsing or stdout formatting.
This module wraps the submitted class in the same adapter used by the offline
reference checker (``scripts/check/check_native_acm_references.py``) so the
runner receives a complete program that reads one JSON argument per line and
prints one JSON result.  The web process never executes code itself.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from interview_forge.core.paths import ROOT

ADAPTER_DIR = ROOT / "scripts" / "check"
CORE_CATALOG = ROOT / "data" / "acm" / "hot200-core.json"

# Problems whose class is not ``Solution``.  ``operation`` names the method a
# design problem's operation list dispatches to when the class exposes several
# public methods (see NativeAcmInput.design / run_reference).
DESIGNS = {
    146: ("LRUCache", ""), 155: ("MinStack", ""), 208: ("Trie", ""), 295: ("MedianFinder", ""),
    244: ("WordDistance", "shortest"), 251: ("Vector2D", ""), 271: ("Codec", ""),
    281: ("ZigzagIterator", ""), 288: ("ValidWordAbbr", "isUnique"), 308: ("NumMatrix", ""),
    346: ("MovingAverage", "next"), 348: ("TicTacToe", "move"), 353: ("SnakeGame", "move"),
    359: ("Logger", "shouldPrintMessage"), 362: ("HitCounter", ""), 379: ("PhoneDirectory", ""),
    428: ("Codec", ""), 431: ("Codec", ""), 716: ("MaxStack", ""),
}

JAVA_IMPORT = re.compile(r"(?m)^import\s+[^;\n]+;[ \t]*$")
JAVA_METHOD = re.compile(
    r"(?m)^[ \t]*(?P<mods>(?:(?:public|private|protected|static|final|abstract|synchronized|native)\s+)*)"
    r"(?P<ret>[\w$.<>\[\],\s?]+?)\s+(?P<name>[A-Za-z_$][\w$]*)\s*\((?P<params>[^)]*)\)\s*\{"
)
_JAVA_DEFAULT = {
    "void": "",
    "boolean": "false",
    "char": "' '",
    "byte": "0",
    "short": "0",
    "int": "0",
    "long": "0L",
    "float": "0.0f",
    "double": "0.0",
}


@lru_cache(maxsize=4)
def adapter_text(name: str) -> str:
    return (ADAPTER_DIR / name).read_text(encoding="utf-8")


def python_program(code: str, volume: str, pid: int) -> str:
    """Wrap a Python ``class Solution``/design class so it reads JSON args and prints JSON."""
    futures = re.findall(r"(?m)^from __future__ import .+$", code)
    body = re.sub(r"(?m)^from __future__ import .+$", "", code)
    adapter = adapter_text("native_acm_python.py")
    function = "hot100_reference" if volume == "hot100" else "run_reference"
    return "\n".join([
        *futures, adapter, "TreeNode = Node", body, "import json, sys",
        "args = [json.loads(line) for line in sys.stdin if line.strip()]",
        f"print(json.dumps({function}({pid}, globals(), args), allow_nan=False))", "",
    ])


def java_program(code: str, pid: int) -> str:
    """Wrap a Java class in the reflective adapter inside one ``Main.java`` unit."""
    model = adapter_text("Hot200Judge.java")
    adapter = adapter_text("NativeAcmInput.java")
    imports = sorted(set(JAVA_IMPORT.findall("\n".join((model, adapter, code)))) - {"import judge.Hot200Judge;"})
    model = JAVA_IMPORT.sub("", model).replace("package judge;", "").replace("public class Hot200Judge", "class Hot200Judge")
    adapter = JAVA_IMPORT.sub("", adapter)
    body = re.sub(r"(?m)^((?:(?:public|abstract|final) +)*)class ", r"\1static class ", JAVA_IMPORT.sub("", code))
    cls, operation = DESIGNS.get(pid, ("Solution", ""))
    if cls == "Solution":
        declarations = re.sub(r"/\*.*?\*/|//[^\n]*", "", code, flags=re.S)
        if "class Solution" not in declarations:
            raise ValueError("Java 代码需要包含 class Solution")
        solution = declarations[declarations.index("class Solution"):]
        signature = re.search(r"(?m)^[ \t]*public[ \t]+[^;{()\n]+?[ \t]+(\w+)[ \t]*\(", solution)
        if not signature:
            raise ValueError("缺少 public 解法方法")
        operation = signature[1]
    main = (
        "public class Main extends NativeAcmInput {\n"
        "    public static void main(String[] argv) throws Exception {\n"
        f'        System.out.println(output({pid}, solve({pid}, "{cls}", "{operation}", readArguments())));\n'
        "    }\n" + body + "\n}\n"
    )
    return "\n".join([*imports, main, model, adapter, ""])


def build_program(key: str, language: str, code: str) -> str:
    """Return a runnable program for the submitted core-mode source."""
    volume, _, number = key.partition("-")
    if volume not in {"hot100", "hot200"} or not number.isdecimal():
        raise ValueError("未知题目")
    if language not in {"python", "java"}:
        raise ValueError("只支持 Python 和 Java")
    pid = int(number)
    return java_program(code, pid) if language == "java" else python_program(code, volume, pid)


@lru_cache(maxsize=1)
def catalog() -> dict:
    if not CORE_CATALOG.is_file():
        return {}
    rows = json.loads(CORE_CATALOG.read_text(encoding="utf-8"))
    return {row["id"]: row for row in rows}


def problem(key: str) -> dict | None:
    """Core-mode presentation data (stubs) for a problem key, if available."""
    entry = catalog().get(key)
    if not entry:
        return None
    return {
        "judge_mode": "core",
        "codes": {"python": entry["stub_python"], "java": entry["stub_java"]},
        "signature": entry.get("signature", ""),
        "method": entry.get("method", ""),
        "class_name": entry.get("class_name", "Solution"),
    }
