# MCP Transport Architecture (RFC — issue #3)

> Draft. Corresponds to the code in `cortex/mcp/transports/` and PR to close #3.

## Problem

`cortex/mcp/client.py` currently hard-codes a single MCP transport (stdio subprocess with newline-delimited JSON-RPC on `stdin`/`stdout`). Issue #3 asks for network transport support, but the MCP spec has evolved:

- **2024-11-05** introduces SSE as a two-endpoint dance (`GET /sse` opens the server→client stream and emits an `endpoint` event carrying the URL to `POST` client→server messages against).
- **2025-03-26** replaces SSE with a **Streamable HTTP** transport: a single URL that accepts `POST` (client→server), `GET` (open long-lived server→client SSE), and `DELETE` (terminate session). Session identity is carried in an `Mcp-Session-Id` header.

Hard-coding either one locks Cortex out of the other. A small transport interface fixes that.

## Design

A new package `cortex/mcp/transports/` with:

```
cortex/mcp/transports/
├── __init__.py             (re-exports)
├── base.py                 (TransportInterface ABC + TransportError)
├── stdio.py                (StdioTransport)
├── sse.py                  (SSETransport, MCP 2024-11-05)
├── streamable_http.py      (StreamableHTTPTransport, MCP 2025-03-26)
└── factory.py              (make_transport(cfg) -> TransportInterface)
```

### `TransportInterface` (ABC)

```python
class TransportInterface(ABC):
    kind: str

    async def open(self) -> None: ...
    async def close(self) -> None: ...
    async def request(self, message: dict, *, timeout: float | None = 30.0) -> dict: ...
    async def notify(self, message: dict) -> None: ...
    def notifications(self) -> AsyncIterator[dict]: ...
```

All implementations:

1. Own the wire protocol (stdio subprocess, SSE, or Streamable HTTP).
2. Correlate JSON-RPC requests to responses by `id`.
3. Surface server-initiated notifications through an async iterator (composable with any event loop / task group).
4. Guarantee `close()` is idempotent and cancels inflight requests with `TransportError`.

### Config schema (v2, backwards-compatible)

`~/.cortex/mcp_servers.json` gains an optional `transport` field. If absent, the transport is inferred:

- has `command` → `stdio` (existing behaviour)
- has `url` and no explicit transport → `sse` (conservative default, older spec)

Explicit form:

```jsonc
{
  "mcpServers": {
    "local_tools":       { "transport": "stdio", "command": "node", "args": ["server.js"] },
    "remote_sse":        { "transport": "sse", "url": "https://mcp.example.com/sse" },
    "remote_streamable": { "transport": "streamable-http", "url": "https://mcp.example.com/mcp" }
  }
}
```

## What this PR does NOT touch

- `cortex/mcp/client.py` is deliberately left untouched. The transports package is added alongside it; the `MCPClientManager` refactor to consume `TransportInterface` is a follow-up PR once this interface is approved. That keeps the diff reviewable and the existing stdio path untouched.

## Follow-up (next PR after this one merges)

1. Refactor `MCPClientManager._initialize_connection`, `_read_stdout`, `_fetch_tools`, `_call_mcp_tool` to delegate to `TransportInterface`.
2. Replace the current threaded reader/writer plumbing with the transports' async surface, driven by an asyncio task per server.
3. Extend the CLI / tool registrations to accept `url`, `transport`, `headers` alongside `command`, `args`, `env`.
4. Add integration tests against a local reference MCP server (fastmcp or the official SDK's example).

## Non-goals for v1 of the interface

- Server-initiated *requests* (method + id from server): out of scope. Only server-initiated notifications are surfaced.
- OAuth 2.0 authorisation flows: headers-only for now; token acquisition is caller's responsibility.
- HTTP/2 or WebSocket transports: not currently in the MCP spec surface for tool clients.

---

*Authored by Senueren under the Quesen bureau, per the ongoing conversation on codexbt/cortex#3.*
