"""MCP transport implementations for Cortex.

See ``docs/mcp-transport-architecture.md`` for the full design rationale.

Exports:
    TransportInterface   — abstract base class for all transports
    TransportError       — common exception type
    StdioTransport       — legacy default, wraps a subprocess
    SSETransport         — MCP 2024-11-05 (SSE + messages POST)
    StreamableHTTPTransport — MCP 2025-03-26 (single URL, GET+POST+DELETE)
    make_transport       — factory: config dict -> TransportInterface
"""
from .base import TransportInterface, TransportError
from .stdio import StdioTransport
from .sse import SSETransport
from .streamable_http import StreamableHTTPTransport
from .factory import make_transport, TRANSPORT_KIND

__all__ = [
    "TransportInterface",
    "TransportError",
    "StdioTransport",
    "SSETransport",
    "StreamableHTTPTransport",
    "make_transport",
    "TRANSPORT_KIND",
]
