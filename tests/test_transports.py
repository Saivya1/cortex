"""Tests for the MCP transport interface + factory.

These tests are offline and cover:

- Factory dispatch on explicit ``transport`` field.
- Factory inference from ``command`` and ``url``.
- Factory error paths.
- Contract shape of every concrete transport (kind attribute, ABC compliance).

Higher-level integration tests against a live MCP server are deliberately
deferred to the client.py refactor PR that follows this one.
"""
from __future__ import annotations

import pytest

from cortex.mcp.transports import (
    StdioTransport,
    SSETransport,
    StreamableHTTPTransport,
    TransportInterface,
    TransportError,
    make_transport,
    TRANSPORT_KIND,
)


# ---------- factory dispatch ----------


def test_factory_stdio_explicit():
    t = make_transport({
        "transport": "stdio",
        "command": "echo",
        "args": ["hi"],
    })
    assert isinstance(t, StdioTransport)
    assert t.kind == "stdio"
    assert t.command == "echo"
    assert t.args == ["hi"]


def test_factory_stdio_inferred_from_command():
    t = make_transport({"command": "node", "args": ["server.js"]})
    assert isinstance(t, StdioTransport)


def test_factory_sse_explicit():
    t = make_transport({
        "transport": "sse",
        "url": "https://mcp.example.com/sse",
        "headers": {"Authorization": "Bearer x"},
    })
    assert isinstance(t, SSETransport)
    assert t.kind == "sse"
    assert t.sse_url == "https://mcp.example.com/sse"
    assert t.headers == {"Authorization": "Bearer x"}


def test_factory_sse_inferred_from_url_only():
    t = make_transport({"url": "https://mcp.example.com/sse"})
    assert isinstance(t, SSETransport)  # conservative default


def test_factory_streamable_http_explicit():
    t = make_transport({
        "transport": "streamable-http",
        "url": "https://mcp.example.com/mcp",
        "request_timeout": 15.0,
    })
    assert isinstance(t, StreamableHTTPTransport)
    assert t.kind == "streamable-http"
    assert t.url == "https://mcp.example.com/mcp"
    assert t.request_timeout == 15.0


def test_factory_rejects_unknown_kind():
    with pytest.raises(TransportError):
        make_transport({"transport": "quantum-entangled", "url": "x"})


def test_factory_rejects_missing_config():
    with pytest.raises(TransportError):
        make_transport({})  # no command, no url, no transport


# ---------- interface / kind contract ----------


@pytest.mark.parametrize(
    "transport, expected_kind",
    [
        (StdioTransport("echo"), "stdio"),
        (SSETransport("https://example.com/sse"), "sse"),
        (StreamableHTTPTransport("https://example.com/mcp"), "streamable-http"),
    ],
)
def test_transport_kinds(transport, expected_kind):
    assert isinstance(transport, TransportInterface)
    assert transport.kind == expected_kind
    assert expected_kind in TRANSPORT_KIND


def test_notify_rejects_message_with_id():
    import asyncio

    t = StdioTransport("echo")
    t._opened = True  # bypass open() for pure interface check
    with pytest.raises(TransportError):
        asyncio.run(t.notify({"jsonrpc": "2.0", "id": 1, "method": "x"}))
    t._closed = True


def test_request_rejects_message_without_id():
    import asyncio

    t = StdioTransport("echo")
    t._opened = True  # bypass open() for pure interface check
    with pytest.raises(TransportError):
        asyncio.run(t.request({"jsonrpc": "2.0", "method": "x"}))
    t._closed = True


def test_kind_constant_is_complete():
    assert set(TRANSPORT_KIND) == {"stdio", "sse", "streamable-http"}
