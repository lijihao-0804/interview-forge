"""One pinned, read-only GitHub stdio process per authorized request."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from subprocess import Popen

from interview_forge.services import project_github

_NAME = "github-mcp-server.exe" if os.name == "nt" else "github-mcp-server"
_PROTOCOL = "2025-06-18"
_MAX_BYTES = 4 * 1024 * 1024
_ERROR = "无法核实 GitHub 只读结果，请稍后再试。"
_FAILURES = (OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError, subprocess.SubprocessError)


def _binary() -> Path:
    path = Path(os.environ.get("IF_GITHUB_MCP_BINARY", ""))
    expected = os.environ.get("IF_GITHUB_MCP_SHA256", "")
    if (not path.is_absolute() or path.name != _NAME or ".." in path.parts
            or os.name == "nt" and not re.fullmatch("[A-Za-z]:", path.drive)
            or not re.fullmatch("[0-9a-fA-F]{64}", expected)
            or path.is_symlink() or not path.is_file() or not os.access(path, os.X_OK)):
        raise ValueError
    with path.open("rb") as binary:
        if hashlib.file_digest(binary, "sha256").hexdigest() != expected.lower():
            raise ValueError
    return path


def enabled() -> bool:
    try:
        _binary()
        return True
    except (OSError, ValueError):
        return False


def _validate(tool, args):
    fixed = {"state":"all", "sort":"updated", "direction":"desc"}
    expected = {"owner", "repo", "page", "perPage"}
    if tool == "list_commits":
        expected.add("sha")
        if type(args.get("sha")) is not str:
            raise ValueError
        project_github._sha(args.get("sha"))
    elif tool == "list_pull_requests":
        expected.update(fixed)
        if any(type(args.get(k)) is not str or args[k] != v for k, v in fixed.items()):
            raise ValueError
    else:
        raise ValueError
    if (set(args) != expected or any(type(k) is not str for k in args)
            or type(args["page"]) is not int or not 1 <= args["page"] <= 5
            or type(args["perPage"]) is not int or args["perPage"] != 10
            or type(args["owner"]) is not str or type(args["repo"]) is not str
            or not 1 <= len(args["owner"]) <= 39 or not 1 <= len(args["repo"]) <= 100):
        raise ValueError
    name = args["owner"] + "/" + args["repo"]
    if project_github._repository(name) != name:
        raise ValueError


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _invalid(_):
    raise ValueError


def _json(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid)


def _result(reply, token):
    if reply.get("isError", False) is not False:
        raise ValueError
    blocks = reply.get("content", [])
    if type(blocks) is not list or len(blocks) > 1:
        raise ValueError
    if "structuredContent" in reply:
        value = reply["structuredContent"]
        if type(value) is dict and set(value) == {"result"} and type(value["result"]) is list:
            value = value["result"]
    elif blocks:
        block = blocks[0]
        if type(block) is not dict or block.get("type") != "text" or type(block.get("text")) is not str:
            raise ValueError
        value = _json(block["text"])
    else:
        raise ValueError
    if type(value) not in (list, dict):
        raise ValueError
    # Check decoded fields too, including a token escaped in nested text JSON.
    wire = json.dumps(value, allow_nan=False, ensure_ascii=False).encode()
    if token.encode() in wire or re.search(rb"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_-]{16,}", wire):
        raise ValueError
    return value


def _exchange(process, tool, arguments, token):
    def send(message):
        raw = json.dumps({"jsonrpc":"2.0", **message}, separators=(",", ":")).encode()
        process.stdin.write(raw + b"\n")
        process.stdin.flush()

    def receive(number, limit):
        line = process.stdout.readline(limit + 1)
        if len(line) > limit or not line.endswith(b"\n"):
            raise ValueError
        frame = _json(line.decode("utf-8"))
        if (type(frame) is not dict or set(frame) != {"jsonrpc", "id", "result"} or frame["jsonrpc"] != "2.0"
                or type(frame["id"]) is not int or frame["id"] != number or type(frame["result"]) is not dict):
            raise ValueError
        return frame["result"]

    send({"id":1, "method":"initialize", "params":{
        "protocolVersion":_PROTOCOL, "capabilities":{}, "clientInfo":{"name":"InterviewForge", "version":"1"},
    }})
    hello = receive(1, 65536)
    info = hello.get("serverInfo")
    if (hello.get("protocolVersion") != _PROTOCOL or type(info) is not dict
            or info.get("name") != "github-mcp-server" or not isinstance(info.get("version"), str)
            or not info["version"] or type(hello.get("capabilities")) is not dict
            or type(hello["capabilities"].get("tools")) is not dict):
        raise ValueError
    send({"method":"notifications/initialized"})
    send({"id":2, "method":"tools/call", "params":{"name":tool, "arguments":arguments}})
    return _result(receive(2, _MAX_BYTES), token)


def _run(binary, token, tool, arguments, deadline):
    env = {"GITHUB_PERSONAL_ACCESS_TOKEN":token}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    argv = [str(binary), "stdio", "--read-only", "--tools", tool]
    if token in str(binary) or time.monotonic() >= deadline:
        raise ValueError
    # Do not inherit a project .env, host override, proxy, trace or log file.
    with tempfile.TemporaryDirectory(prefix="if-mcp-") as cwd, Popen(
        argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        cwd=cwd, env=env, shell=False, close_fds=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as child:
        # Windows pipe reads cannot be timed out with select(). Keep both
        # blocking directions in one worker and the kill handle in the caller.
        result = []

        def exchange():
            try:
                result.append(_exchange(child, tool, arguments, token))
            except _FAILURES:
                # Leave the result empty. Never forward parser errors, remote messages or stderr.
                return

        worker = threading.Thread(target=exchange, daemon=True)
        try:
            worker.start()
            worker.join(max(0, deadline - time.monotonic()))
            if worker.is_alive() or not result or time.monotonic() >= deadline:
                raise ValueError
            return result[0]
        finally:
            if child.poll() is None:
                child.kill()
            child.wait()
            if worker.is_alive():
                worker.join(1)


def call(token: str, tool: str, arguments: dict, *, timeout: float = 12.0) -> list | dict:
    """Execute one call without retries. Return untrusted JSON for business-layer projection."""
    try:
        if (type(token) is not str or not re.fullmatch("ghu_[A-Za-z0-9_-]{16,512}", token)
                or type(timeout) not in (float, int) or not 0 < timeout <= 30
                or type(tool) is not str or type(arguments) is not dict):
            raise ValueError
        deadline = time.monotonic() + timeout
        args = arguments.copy()
        _validate(tool, args)
        if token in json.dumps(args):
            raise ValueError
        return _run(_binary(), token, tool, args, deadline)
    except _FAILURES:
        # Raise outside the handler so the public error has no private cause
        # or context, including on spawn and temporary-directory failures.
        failure = ValueError(_ERROR)
    raise failure
