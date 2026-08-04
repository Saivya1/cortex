"""Tests for the transport-backed MCPClientManager refactor.

Uses a MockTransport that fully implements TransportInterface with an in-memory
reply table — no subprocess, no network, no threads inside the transport. The
manager's background asyncio loop is still exercised end-to-end, which is
precisely the surface we want to test.
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Callable

import pytest

from cortex.mcp.transports import TransportInterface, TransportError
from cortex.mcp import transports as transports_pkg


# ---------- MockTransport ----------


class MockTransport(TransportInterface):
    kind = "mock"

    def __init__(self, tools=None, tool_reply=None):
        super().__init__()
        self._tools = tools or []
        self._tool_reply = tool_reply or (lambda name, args: {"content": [{"type": "text", "text": "ok"}]})
        self.sent: list[dict] = []
        self.notifications_sent: list[dict] = []
        self._notifications_queue: asyncio.Queue = None  # created on open

    async def open(self) -> None:
        if self._opened:
            raise TransportError("MockTransport already opened")
        self._opened = True
        self._notifications_queue = asyncio.Queue()

    async def close(self) -> None:
        self._closed = True

    async def request(self, message, *, timeout=30.0):
        self.sent.append(message)
        method = message.get("method")
        rid = message.get("id")
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "serverInfo": {"name": "mock", "version": "0"},
                },
            }
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": self._tools}}
        if method == "tools/call":
            name = message["params"]["name"]
            args = message["params"]["arguments"]
            return {"jsonrpc": "2.0", "id": rid, "result": self._tool_reply(name, args)}
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"unknown method {method}"}}

    async def notify(self, message) -> None:
        if "id" in message:
            raise TransportError("notify() called with an id")
        self.notifications_sent.append(message)

    def notifications(self) -> AsyncIterator[dict]:
        from cortex.mcp.transports.stdio import _QueueIter
        return _QueueIter(self._notifications_queue)


# ---------- helpers ----------


def _install_mock_factory(monkeypatch, mock_transport: MockTransport):
    def fake_make(cfg):
        return mock_transport
    # Monkeypatch the module-level make_transport that client.py imports.
    monkeypatch.setattr(
        "cortex.mcp.client.make_transport", fake_make
    )


def _fresh_manager():
    # Import inside so registry does not accumulate tool registrations across tests.
    from cortex.mcp import client as client_mod
    import importlib
    importlib.reload(client_mod)
    return client_mod


# ---------- tests ----------


def test_manager_starts_stdio_via_transport(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    tools = [
        {"name": "echo", "description": "echoes", "inputSchema": {"type": "object", "properties": {"msg": {"type": "string"}}}}
    ]
    mock = MockTransport(tools=tools)
    _install_mock_factory(monkeypatch, mock)

    mgr = client_mod.MCPClientManager()
    mgr.add_server("local", command="echo", args=[])
    assert mgr.start_server("local") is True
    assert "local" in mgr.transports

    # initialize + tools/list were sent
    methods = [m.get("method") for m in mock.sent]
    assert "initialize" in methods
    assert "tools/list" in methods
    # notifications/initialized was sent as a notification (no id)
    assert any(
        n.get("method") == "notifications/initialized" for n in mock.notifications_sent
    )

    mgr.stop_server("local")
    assert "local" not in mgr.transports
    mgr.cleanup()


def test_manager_dispatches_tool_call_through_transport(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    tools = [
        {"name": "echo", "description": "echoes", "inputSchema": {"type": "object", "properties": {}}}
    ]

    def reply(name, args):
        return {"content": [{"type": "text", "text": f"echoed:{args.get('msg')}"}]}

    mock = MockTransport(tools=tools, tool_reply=reply)
    _install_mock_factory(monkeypatch, mock)

    mgr = client_mod.MCPClientManager()
    mgr.add_server("m", command="x")
    assert mgr.start_server("m") is True

    result = mgr._call_mcp_tool("m", "echo", {"msg": "hi"})
    assert result.success is True
    assert result.output == "echoed:hi"

    mgr.cleanup()


def test_manager_add_server_supports_url_and_transport(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    mgr = client_mod.MCPClientManager()

    # SSE-shaped config
    assert mgr.add_server(
        "remote_sse",
        transport="sse",
        url="https://mcp.example.com/sse",
        headers={"Authorization": "Bearer x"},
    ) is True
    assert mgr.servers["remote_sse"]["transport"] == "sse"
    assert mgr.servers["remote_sse"]["url"] == "https://mcp.example.com/sse"
    assert mgr.servers["remote_sse"]["headers"] == {"Authorization": "Bearer x"}

    # Streamable HTTP config
    assert mgr.add_server(
        "remote_streamable",
        transport="streamable-http",
        url="https://mcp.example.com/mcp",
    ) is True
    assert mgr.servers["remote_streamable"]["transport"] == "streamable-http"

    # Backwards-compat: command-only
    assert mgr.add_server("local", command="node", args=["server.js"]) is True
    assert mgr.servers["local"]["command"] == "node"
    assert "transport" not in mgr.servers["local"]  # inferred by factory

    # Reject when neither command nor url provided
    assert mgr.add_server("broken") is False

    mgr.cleanup()


def test_list_mcp_servers_reports_transport_kind(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    mgr = client_mod.MCPClientManager()
    mgr.add_server("a", command="x")
    mgr.add_server("b", transport="sse", url="https://x.example.com/sse")
    mgr.add_server("c", transport="streamable-http", url="https://x.example.com/mcp")

    entries = {e["name"]: e for e in mgr.list_mcp_servers()}
    assert entries["a"]["transport"] == "stdio"
    assert entries["b"]["transport"] == "sse"
    assert entries["c"]["transport"] == "streamable-http"
    for e in entries.values():
        assert e["status"] == "configured"

    mgr.cleanup()


def test_manager_handles_transport_open_failure(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    class ExplodingTransport(MockTransport):
        async def open(self):
            raise TransportError("nope")

    _install_mock_factory(monkeypatch, ExplodingTransport())

    mgr = client_mod.MCPClientManager()
    mgr.add_server("boom", command="x")
    assert mgr.start_server("boom") is False
    assert "boom" not in mgr.transports

    mgr.cleanup()


def test_call_mcp_tool_returns_error_when_server_not_running(monkeypatch, tmp_path):
    monkeypatch.setattr("cortex.mcp.client.MCP_CONFIG_FILE", tmp_path / "mcp_servers.json")
    client_mod = _fresh_manager()

    mgr = client_mod.MCPClientManager()
    result = mgr._call_mcp_tool("ghost", "anything", {})
    assert result.success is False
    assert "not running" in (result.error or "")
    mgr.cleanup()
