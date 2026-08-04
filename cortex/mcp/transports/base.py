"""Transport interface for the MCP client.

Design goal (see issue #3 discussion): allow ``cortex/mcp/client.py`` to
speak Model Context Protocol over any of the currently spec'd transports
— stdio, SSE (2024-11-05), Streamable HTTP (2025-03-26) — without
hard-coding a single transport's mechanics into the client. New transports
can be added by implementing this ABC and registering them in
``transports.factory.make_transport``.

Protocol invariants (transport-agnostic):

1. Every message is JSON-RPC 2.0.
2. Requests carry an ``id``; notifications do not.
3. ``initialize`` MUST be the first request; ``initialized`` notification
   MUST follow before any tools/resources call.
4. Transports are session-scoped: two ``open()`` calls on the same
   transport instance yield an implementation-defined error.
"""
from __future__ import annotations

import asyncio
import json
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator


class TransportError(RuntimeError):
    """Raised by any transport when the underlying channel fails.

    Subclasses may attach protocol-specific detail via ``args``.
    """


class TransportInterface(ABC):
    """Abstract base class for an MCP transport session.

    Concrete implementations own the wire protocol; the client layer above
    them is transport-agnostic and speaks in terms of JSON-RPC messages.

    Lifecycle:
        transport = make_transport(cfg)
        await transport.open()
        response = await transport.request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}})
        await transport.notify({"jsonrpc": "2.0", "method": "notifications/initialized"})
        # ... tools/list, tools/call, resources/list, ...
        await transport.close()

    Notifications (server -> client) are surfaced through ``notifications()``
    as an async iterator so callers can compose them with their own event
    loop / task group.
    """

    # Every transport declares its kind so a server config can be routed
    # by the factory. See ``transports.factory.TRANSPORT_KIND``.
    kind: str = "abstract"

    def __init__(self) -> None:
        self._opened: bool = False
        self._closed: bool = False

    # ---- lifecycle ---------------------------------------------------

    @abstractmethod
    async def open(self) -> None:
        """Open the underlying channel and complete any handshake.

        For stdio this spawns the subprocess. For SSE this establishes
        the SSE stream and captures the messages POST endpoint from the
        initial ``endpoint`` event. For Streamable HTTP this may or may
        not open a GET stream immediately (deferred until first
        notification demand).
        """

    @abstractmethod
    async def close(self) -> None:
        """Close the channel and release any resources.

        MUST be idempotent — calling ``close()`` twice is a no-op on the
        second call. MUST cancel any inflight ``request()`` futures with
        ``TransportError``.
        """

    # ---- JSON-RPC surface -------------------------------------------

    @abstractmethod
    async def request(
        self,
        message: dict[str, Any],
        *,
        timeout: float | None = 30.0,
    ) -> dict[str, Any]:
        """Send a JSON-RPC request and return the matching response.

        ``message`` MUST be a valid JSON-RPC 2.0 request object with an
        ``id`` field. The returned dict is the raw response object.

        Raises:
            TransportError: on channel failure or unmatched response.
            asyncio.TimeoutError: if the response does not arrive in time.
        """

    @abstractmethod
    async def notify(self, message: dict[str, Any]) -> None:
        """Send a JSON-RPC notification (no ``id``, no response expected)."""

    @abstractmethod
    def notifications(self) -> AsyncIterator[dict[str, Any]]:
        """Async iterator over server-initiated notifications.

        Each yielded dict is a JSON-RPC 2.0 notification object
        (``method`` set, no ``id``). Server-initiated *requests* (which
        do carry an ``id`` and expect a response) are out of scope for
        v1 of this interface and will raise ``NotImplementedError`` if
        received.
        """

    # ---- helpers -----------------------------------------------------

    @staticmethod
    def _dump(msg: dict[str, Any]) -> bytes:
        """Canonical JSON serialisation used by every concrete transport."""
        return json.dumps(msg, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def _load(raw: str | bytes) -> dict[str, Any]:
        return json.loads(raw)

    def _assert_opened(self) -> None:
        if not self._opened:
            raise TransportError(f"{type(self).__name__} not opened")
        if self._closed:
            raise TransportError(f"{type(self).__name__} already closed")

    async def __aenter__(self) -> "TransportInterface":
        await self.open()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()
