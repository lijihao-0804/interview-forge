"""Stateless MCP endpoint with a single closed, public-data-only tool."""
import hmac
import json
import os

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from interview_forge.ai.tools.builtins.problem import public_hot100_problem

router = APIRouter()
VERSION = "2025-11-25"
TOOL = {
    "name": "get_problem",
    "description": "根据整数题号读取本站公开 Hot100 题目、解题要点与资料编号 ref。",
    "inputSchema": {
        "type": "object", "additionalProperties": False, "required": ["problem_id"],
        "properties": {"problem_id": {"type": "integer", "minimum": 1, "maximum": 9999}},
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
}


def _error(request_id, code, message):
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _reply(request_id, result):
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result},
                        headers={"Cache-Control": "no-store"})


@router.post("/mcp/learning", include_in_schema=False)
async def handle_learning_mcp(request: Request):
    token = os.environ.get("IF_HINT_MCP_TOKEN", "")
    if len(token) < 32:
        return Response(status_code=404)
    if request.headers.getlist("origin") and request.headers.getlist("origin") != ["https://hot100.xyz"]:
        return Response(status_code=403)
    headers = request.headers.getlist("authorization")
    if len(headers) != 1 or not hmac.compare_digest(headers[0].encode(), b"Bearer " + token.encode()):
        return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return Response(status_code=415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16384:
            return Response(status_code=413)
        body.extend(chunk)
    try:
        rpc = json.loads(body)
    except (ValueError, RecursionError):
        return _error(None, -32700, "Invalid JSON")
    if not isinstance(rpc, dict) or rpc.get("jsonrpc") != "2.0" or not isinstance(rpc.get("method"), str):
        return _error(None, -32600, "Invalid request")
    method, rid, params = rpc["method"], rpc.get("id"), rpc.get("params", {})
    if "id" not in rpc and method.startswith("notifications/"):
        return Response(status_code=202)
    if type(rid) not in (str, int) or not isinstance(params, dict):
        return _error(None, -32600, "Invalid request")
    if method == "initialize":
        return _reply(rid, {"protocolVersion": VERSION, "capabilities": {"tools": {"listChanged": False}},
                            "serverInfo": {"name": "interview-forge-hot100", "version": "1.0"}})
    if request.headers.get("mcp-protocol-version", VERSION) != VERSION:
        return Response(status_code=400)
    if method == "ping":
        return _reply(rid, {})
    if method == "tools/list":
        return _reply(rid, {"tools": [TOOL]})
    if method != "tools/call":
        return _error(rid, -32601, "Method not found")
    args = params.get("arguments")
    if (params.get("name") != "get_problem" or set(params) - {"name", "arguments", "_meta"}
            or not isinstance(args, dict) or set(args) != {"problem_id"}
            or type(args["problem_id"]) is not int or not 0 < args["problem_id"] <= 9999):
        return _error(rid, -32602, "Invalid tool or arguments")
    problem = public_hot100_problem(args["problem_id"])
    if problem is None:
        return _reply(rid, {"isError": True, "content": [{"type": "text", "text": "题号不在公开目录中"}]})
    data = {key: problem[key] for key in ("problem_id", "title", "topic", "difficulty", "study_notes", "ref")}
    return _reply(rid, {"isError": False, "structuredContent": data,
                        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]})
