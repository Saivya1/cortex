"""Config-driven transport factory.

Maps a per-server entry in ``~/.cortex/mcp_servers.json`` to a concrete
``TransportInterface`` instance. Schema (v2 additions for issue #3):

```jsonc
{
  "mcpServers": {
    // stdio (existing, default when "command" is set)
    "local_tools": {
      "transport": "stdio",           // optional; inferred from "command"
      "command": "node",
      "args": ["server.js"],
      "env": {}
    },

    // SSE (2024-11-05)
    "remote_sse": {
      "transport": "sse",
      "url": "https://mcp.example.com/sse",
      "headers": { "Authorization": "Bearer ..." }
    },

    // Streamable HTTP (2025-03-26)
    "remote_streamable": {
      "transport": "streamable-http",
      "url": "https://mcp.example.com/mcp",
      "headers": { "Authorization": "Bearer ..." }
    }
  }
}
```

Backward compatibility: entries with a ``command`` field and no
``transport`` field default to ``stdio``.
"""
from __future__ import annotations

from typing import Any

from .base import TransportInterface, TransportError
from .stdio import StdioTransport
from .sse import SSETransport
from .streamable_http import StreamableHTTPTransport

TRANSPORT_KIND = ("stdio", "sse", "streamable-http")


def _infer_kind(cfg: dict[str, Any]) -> str:
    declared = cfg.get("transport")
    if declared:
        if declared not in TRANSPORT_KIND:
            raise TransportError(
                f"unknown transport kind {declared!r}; expected one of {TRANSPORT_KIND}"
            )
        return declared
    if "command" in cfg:
        return "stdio"
    if "url" in cfg:
        # unspecified network transport -> conservative default to SSE (older spec)
        return "sse"
    raise TransportError(
        "cannot infer transport from server config: need \"transport\", \"command\", or \"url\""
    )


def make_transport(cfg: dict[str, Any]) -> TransportInterface:
    """Instantiate a transport from a per-server config dict."""
    kind = _infer_kind(cfg)
    if kind == "stdio":
        return StdioTransport(
            command=cfg["command"],
            args=cfg.get("args") or [],
            env=cfg.get("env") or {},
        )
    if kind == "sse":
        return SSETransport(
            url=cfg["url"],
            headers=cfg.get("headers") or {},
            connect_timeout=float(cfg.get("connect_timeout", 10.0)),
        )
    if kind == "streamable-http":
        return StreamableHTTPTransport(
            url=cfg["url"],
            headers=cfg.get("headers") or {},
            open_notification_stream=bool(cfg.get("open_notification_stream", True)),
            request_timeout=float(cfg.get("request_timeout", 30.0)),
        )
    # unreachable given _infer_kind
    raise TransportError(f"unhandled transport kind {kind!r}")
