"""Model Context Protocol (MCP) server over stdio — zero dependencies.

Implemented directly on JSON-RPC 2.0 (newline-delimited, per the MCP stdio
transport) so the package keeps its zero-runtime-dependency promise: no
``mcp`` SDK, no pydantic, nothing to install beyond this package.

Run it:
    ai-visibility-audit-mcp
    uvx --from ai-visibility-audit ai-visibility-audit-mcp
    python -m ai_visibility_audit.mcp_server

Tools: ``audit_url``, ``compare_urls``, ``generate_fixes``.
stdout is reserved for protocol messages; diagnostics go to stderr.
"""

from __future__ import annotations

import json
import sys

from . import __version__
from .audit import run_audit, run_site_audit
from .compare import build_comparison
from .fix import generate_fixes

SERVER_NAME = "ai-visibility-audit"
# Protocol revisions this server can speak. We echo the client's version
# when we support it and otherwise answer with our newest.
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
LATEST_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[-1]

_COMMON_PROPS = {
    "timeout": {
        "type": "number", "minimum": 1, "maximum": 60, "default": 15,
        "description": "Per-request timeout in seconds.",
    },
    "live_bots": {
        "type": "boolean", "default": True,
        "description": "Also fetch the homepage as GPTBot/ClaudeBot/"
                       "PerplexityBot/Googlebot to verify bots are served.",
    },
    "site": {
        "type": "boolean", "default": False,
        "description": "Audit the whole site via its sitemap instead of "
                       "a single page.",
    },
    "max_pages": {
        "type": "integer", "minimum": 1, "maximum": 100, "default": 20,
        "description": "With site=true: maximum sitemap pages to audit.",
    },
}

TOOLS = [
    {
        "name": "audit_url",
        "title": "Audit AI visibility of a URL",
        "description": (
            "Score how visible a website is to AI answer engines "
            "(ChatGPT, Claude, Gemini, Perplexity) out of 100: robots.txt "
            "AI-bot rules, live bot-access fetch, llms.txt, JSON-LD "
            "structured data, raw-HTML legibility, freshness, entity fact "
            "density, meta/language. Returns the full check-by-check report."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string",
                        "description": "Site or page URL (https:// added if missing)."},
                **_COMMON_PROPS,
            },
            "required": ["url"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "compare_urls",
        "title": "Compare AI visibility against competitors",
        "description": (
            "Audit a site and one or more competitor URLs with the same "
            "mode and return a head-to-head comparison: score deltas, "
            "per-category deltas, and the exact checks each rival beats "
            "the main site on (the action list). Fetch failures are "
            "flagged, never presented as wins."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string",
                        "description": "Your site or page URL."},
                "competitors": {
                    "type": "array", "items": {"type": "string"},
                    "minItems": 1, "maxItems": 5,
                    "description": "Competitor URLs to audit the same way.",
                },
                **_COMMON_PROPS,
            },
            "required": ["url", "competitors"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "generate_fixes",
        "title": "Generate draft fix files for a URL",
        "description": (
            "Draft the files an audit typically finds missing: an "
            "llms.txt, an AI-crawler robots.txt snippet to merge, "
            "JSON-LD schema suggestions, and a FIXES.md checklist. "
            "Built only from facts the site itself serves; unknowns are "
            "explicit TODO placeholders for human review — nothing is "
            "published or written anywhere."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string",
                        "description": "Site or page URL."},
                "timeout": _COMMON_PROPS["timeout"],
                "max_pages": _COMMON_PROPS["max_pages"],
            },
            "required": ["url"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
]


class ToolError(Exception):
    """Invalid tool arguments — reported as an isError tool result."""


def _require_url(args: dict, key: str = "url") -> str:
    url = args.get(key)
    if not isinstance(url, str) or not url.strip():
        raise ToolError(f"'{key}' is required and must be a non-empty string")
    return url.strip()


def _bounded_number(args: dict, key: str, default, lo, hi):
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError(f"'{key}' must be a number")
    return max(lo, min(hi, value))


def _bool(args: dict, key: str, default: bool) -> bool:
    value = args.get(key, default)
    if not isinstance(value, bool):
        raise ToolError(f"'{key}' must be a boolean")
    return value


def _run(url: str, args: dict):
    timeout = float(_bounded_number(args, "timeout", 15, 1, 60))
    live_bots = _bool(args, "live_bots", True)
    if _bool(args, "site", False):
        max_pages = int(_bounded_number(args, "max_pages", 20, 1, 100))
        return run_site_audit(url, timeout=timeout, live_bots=live_bots,
                              max_pages=max_pages)
    return run_audit(url, timeout=timeout, live_bots=live_bots)


def call_tool(name: str, args: dict) -> dict:
    """Execute one tool; returns the structured payload (JSON-able)."""
    if not isinstance(args, dict):
        raise ToolError("tool arguments must be an object")
    if name == "audit_url":
        return _run(_require_url(args), args).to_dict()
    if name == "compare_urls":
        url = _require_url(args)
        rivals = args.get("competitors")
        if (not isinstance(rivals, list) or not 1 <= len(rivals) <= 5
                or not all(isinstance(r, str) and r.strip() for r in rivals)):
            raise ToolError("'competitors' must be an array of 1-5 URL strings")
        main = _run(url, args)
        return build_comparison(
            main, [_run(r.strip(), args) for r in rivals]).to_dict()
    if name == "generate_fixes":
        url = _require_url(args)
        timeout = float(_bounded_number(args, "timeout", 15, 1, 60))
        max_pages = int(_bounded_number(args, "max_pages", 20, 1, 100))
        return generate_fixes(url, timeout=timeout,
                              max_pages=max_pages).to_dict()
    raise ToolError(f"unknown tool: {name}")


# ------------------------------------------------------------------ JSON-RPC

def _result(req_id, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


def handle_message(msg) -> dict | None:
    """One decoded JSON-RPC message -> response dict, or None (notification)."""
    if not isinstance(msg, dict):
        return _error(None, -32600, "Invalid Request: expected an object")
    method = msg.get("method")
    req_id = msg.get("id")
    is_notification = "id" not in msg
    params = msg.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = (requested if requested in SUPPORTED_PROTOCOL_VERSIONS
                   else LATEST_PROTOCOL_VERSION)
        return _result(req_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": __version__},
            "instructions": (
                "Audit how visible a website is to AI answer engines. "
                "Use audit_url for one site, compare_urls for a "
                "head-to-head against competitors, generate_fixes for "
                "draft llms.txt/robots/schema files (human review "
                "required before publishing)."
            ),
        })
    if is_notification:
        return None  # notifications/initialized, notifications/cancelled, ...
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str):
            return _error(req_id, -32602, "Invalid params: 'name' is required")
        try:
            payload = call_tool(name, params.get("arguments") or {})
        except ToolError as e:
            return _result(req_id, {
                "content": [{"type": "text", "text": str(e)}],
                "isError": True,
            })
        except Exception as e:  # never take the server down for one call
            print(f"ai-visibility-audit-mcp: tool {name} failed: {e}",
                  file=sys.stderr)
            return _result(req_id, {
                "content": [{"type": "text",
                             "text": f"tool failed: {type(e).__name__}: {e}"}],
                "isError": True,
            })
        return _result(req_id, {
            "content": [{"type": "text",
                         "text": json.dumps(payload, indent=2,
                                            ensure_ascii=False)}],
            "structuredContent": payload,
            "isError": False,
        })
    return _error(req_id, -32601, f"Method not found: {method}")


def serve(stdin=None, stdout=None) -> int:
    """Newline-delimited JSON-RPC loop (MCP stdio transport)."""
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            response = _error(None, -32700, f"Parse error: {e}")
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
            continue
        response = handle_message(msg)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv and argv[0] in ("-V", "--version"):
        print(f"{SERVER_NAME}-mcp {__version__}")
        return 0
    if argv:
        print(f"ai-visibility-audit-mcp: unknown argument {argv[0]!r} "
              "(this server speaks MCP over stdio; try --help)",
              file=sys.stderr)
        return 2
    return serve()


if __name__ == "__main__":
    sys.exit(main())
