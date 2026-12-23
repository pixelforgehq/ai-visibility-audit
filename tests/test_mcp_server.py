"""MCP server tests — protocol handling only, no network.

Tool execution is monkeypatched so these tests verify the JSON-RPC/MCP
surface (initialize, tools/list, tools/call, errors, notifications),
not the audit itself (covered elsewhere).
"""

import io
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ai_visibility_audit import mcp_server
from ai_visibility_audit.audit import AuditReport


def _fake_report(url, **_kw):
    return AuditReport(url=url, score=42.0, band="Partially visible")


def test_initialize_echoes_supported_protocol_version():
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                   "clientInfo": {"name": "test", "version": "0"}},
    })
    assert resp["id"] == 1
    assert resp["result"]["protocolVersion"] == "2025-03-26"
    assert resp["result"]["serverInfo"]["name"] == "ai-visibility-audit"
    assert "tools" in resp["result"]["capabilities"]


def test_initialize_unknown_version_falls_back_to_latest():
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 2, "method": "initialize",
        "params": {"protocolVersion": "1999-01-01"},
    })
    assert resp["result"]["protocolVersion"] == mcp_server.LATEST_PROTOCOL_VERSION


def test_tools_list_exposes_audit_compare_and_fix():
    resp = mcp_server.handle_message(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tools = {t["name"]: t for t in resp["result"]["tools"]}
    assert set(tools) == {"audit_url", "compare_urls", "generate_fixes"}
    for tool in tools.values():
        assert tool["inputSchema"]["type"] == "object"
        assert "url" in tool["inputSchema"]["required"]
        assert tool["annotations"]["readOnlyHint"] is True
    assert "competitors" in tools["compare_urls"]["inputSchema"]["required"]


def test_tools_call_audit_url(monkeypatch):
    monkeypatch.setattr(mcp_server, "run_audit", _fake_report)
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 4, "method": "tools/call",
        "params": {"name": "audit_url",
                   "arguments": {"url": "https://example.com"}},
    })
    result = resp["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["score"] == 42.0
    assert json.loads(result["content"][0]["text"])["band"] == "Partially visible"


def test_tools_call_compare_urls(monkeypatch):
    monkeypatch.setattr(mcp_server, "run_audit", _fake_report)
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "compare_urls",
                   "arguments": {"url": "https://a.example",
                                 "competitors": ["https://b.example"]}},
    })
    payload = resp["result"]["structuredContent"]
    assert payload["main"]["url"] == "https://a.example"
    assert payload["rivals"][0]["url"] == "https://b.example"
    assert "versus" in payload


def test_tools_call_generate_fixes(monkeypatch):
    class _Bundle:
        def to_dict(self):
            return {"url": "https://example.com", "error": None,
                    "files": {"llms.txt": "# Example\n"}}
    monkeypatch.setattr(mcp_server, "generate_fixes",
                        lambda url, **_kw: _Bundle())
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 6, "method": "tools/call",
        "params": {"name": "generate_fixes",
                   "arguments": {"url": "https://example.com"}},
    })
    assert "llms.txt" in resp["result"]["structuredContent"]["files"]


def test_tools_call_bad_arguments_is_tool_error_not_crash():
    for arguments in ({}, {"url": ""}, {"url": 42},
                      {"url": "https://x.example", "timeout": "soon"}):
        resp = mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "audit_url", "arguments": arguments},
        })
        assert resp["result"]["isError"] is True


def test_tools_call_compare_requires_competitors():
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 8, "method": "tools/call",
        "params": {"name": "compare_urls",
                   "arguments": {"url": "https://a.example",
                                 "competitors": []}},
    })
    assert resp["result"]["isError"] is True


def test_unknown_tool_and_method():
    resp = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 9, "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    assert resp["result"]["isError"] is True
    resp = mcp_server.handle_message(
        {"jsonrpc": "2.0", "id": 10, "method": "resources/list"})
    assert resp["error"]["code"] == -32601


def test_ping_and_notifications():
    assert mcp_server.handle_message(
        {"jsonrpc": "2.0", "id": 11, "method": "ping"})["result"] == {}
    assert mcp_server.handle_message(
        {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_serve_stdio_round_trip(monkeypatch):
    monkeypatch.setattr(mcp_server, "run_audit", _fake_report)
    requests = "\n".join(json.dumps(m) for m in [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "audit_url",
                    "arguments": {"url": "https://example.com"}}},
    ]) + "\nnot json at all\n"
    out = io.StringIO()
    assert mcp_server.serve(io.StringIO(requests), out) == 0
    lines = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [line.get("id") for line in lines] == [1, 2, 3, None]
    assert lines[-1]["error"]["code"] == -32700  # parse error, server survives
