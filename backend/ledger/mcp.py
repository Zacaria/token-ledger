"""Stateless, read-only MCP over Streamable HTTP (JSON responses)."""

import json

from django.http import HttpResponse, JsonResponse

from .provider import BudgetExceeded
from .reads import read_history, read_models, read_prices
from .usage import count

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
TOOLS = {
    "search_models": ("Search the model catalog by name or model ID.", "search", 100, read_models),
    "get_prices": (
        "Get USD rates per million tokens for a catalog model ID, or omit model for the starter comparison.",
        "model",
        255,
        read_prices,
    ),
    "get_price_history": (
        "Get the daily price history of a catalog model (USD per million tokens) and its change since the first recorded day; omit model for the starter models.",
        "model",
        255,
        read_history,
    ),
}


def error(request_id, code, message, status=200):
    return JsonResponse(
        {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}},
        status=status,
    )


def tool_list():
    return [
        {
            "name": name,
            "description": description,
            "annotations": {"readOnlyHint": True},
            "inputSchema": {
                "type": "object",
                "properties": {arg: {"type": "string", "maxLength": limit}},
                "additionalProperties": False,
            },
        }
        for name, (description, arg, limit, _) in TOOLS.items()
    ]


def mcp(request):
    origin = request.headers.get("Origin")
    if origin is not None and origin != f"{request.scheme}://{request.get_host()}":
        return error(None, -32000, "Untrusted origin.", 403)
    if request.method != "POST":
        return HttpResponse(status=405, headers={"Allow": "POST"})
    version = request.headers.get("MCP-Protocol-Version")
    if version is not None and version not in VERSIONS:
        return error(None, -32600, "Unsupported MCP protocol version.", 400)
    if request.content_type != "application/json":
        return error(None, -32600, "Expected application/json.", 415)
    body = request.read(16385)
    if len(body) > 16384:
        return error(None, -32600, "Maximum message size is 16 KiB.", 413)
    try:
        msg = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        return error(None, -32700, "Invalid JSON.", 400)
    if (
        not isinstance(msg, dict)
        or msg.get("jsonrpc") != "2.0"
        or not isinstance(msg.get("method"), str)
    ):
        return error(None, -32600, "Invalid request.", 400)
    method = msg["method"]
    if "id" not in msg:
        return HttpResponse(status=202)
    rid = msg["id"]
    if type(rid) not in (str, int):
        return error(None, -32600, "Invalid request ID.", 400)
    params = msg.get("params", {})
    if not isinstance(params, dict):
        return error(rid, -32602, "Expected named parameters.")
    if method == "initialize":
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            return error(rid, -32602, "Missing protocolVersion.")
        result = {
            "protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "token-ledger", "version": "1.0.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in TOOLS or not isinstance(args, dict):
            return error(rid, -32602, "Unknown tool or invalid arguments.")
        _, arg, limit, reader = TOOLS[name]
        if set(args) - {arg} or (
            arg in args and (not isinstance(args[arg], str) or len(args[arg]) > limit)
        ):
            return error(rid, -32602, "Invalid tool arguments.")
        try:
            data, status = reader(**args)
        except BudgetExceeded:
            data, status = (
                {"error": "Provider request budget reached.", "retry_after_seconds": 60},
                429,
            )
        if status == 200:
            count(request, "mcp")
        result = {"content": [{"type": "text", "text": json.dumps(data)}], "isError": status != 200}
    else:
        return error(rid, -32601, "Method not found.")
    return JsonResponse({"jsonrpc": "2.0", "id": rid, "result": result})
