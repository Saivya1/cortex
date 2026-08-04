"""Streamable HTTP transport for MCP (2025-03-26 spec).

The 2025-03-26 revision replaces the two-endpoint SSE dance with a single
URL that speaks:

- ``POST`` for client->server JSON-RPC (request or notification)
  - server MAY reply with ``application/json`` (single response) or
    ``text/event-stream`` (streamed responses / progress events).
- ``GET`` to open a long-lived server->client SSE stream.
- ``DELETE`` to terminate the session (optional).

Session identity is carried via the ``Mcp-Session-Id`` header (set by the
server on the initial ``initialize`` response; the client MUST echo it on
every subsequent request).

This file implements the client side of that surface.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator

import requests

from .base import TransportInterface, TransportError


class StreamableHTTPTransport(TransportInterface):
    kind = "streamable-http"

    def __init__(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        open_notification_stream: bool = True,
        request_timeout: float = 30.0,
    ) -> None:
        super().__init__()
        self.url = url
        self.headers = dict(headers or {})
        self.open_notification_stream = open_notification_stream
        self.request_timeout = request_timeout

        self._session: requests.Session | None = None
        self._session_id: str | None = None
        self._notifications: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._pending: dict[int | str, asyncio.Future[dict[str, Any]]] = {}
        self._stream_response: requests.Response | None = None
        self._reader_task: asyncio.Task[None] | None = None

    # ---- lifecycle ---------------------------------------------------

    async def open(self) -> None:
        if self._opened:
            raise TransportError("StreamableHTTPTransport already opened")
        self._session = requests.Session()
        self._opened = True
        # The server->client SSE GET is optional; we defer it until
        # ``initialize`` succeeds and Mcp-Session-Id is set.

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for fut in self._pending.values():
            if not fut.done():
                fut.set_exception(TransportError("StreamableHTTPTransport closed"))
        self._pending.clear()
        if self._reader_task:
            self._reader_task.cancel()
        if self._stream_response:
            try:
                self._stream_response.close()
            except Exception:
                pass
        if self._session:
            try:
                # Best-effort DELETE per spec (may not be supported by server)
                if self._session_id:
                    self._session.delete(
                        self.url,
                        headers=self._hdrs(),
                        timeout=5.0,
                    )
            except Exception:
                pass
            try:
                self._session.close()
            except Exception:
                pass

    # ---- JSON-RPC surface -------------------------------------------

    async def request(
        self,
        message: dict[str, Any],
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        self._assert_opened()
        assert self._session is not None
        t = timeout if timeout is not None else self.request_timeout
        loop = asyncio.get_running_loop()

        def _post() -> requests.Response:
            r = self._session.post(
                self.url,
                data=self._dump(message),
                headers={
                    **self._hdrs(),
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                },
                timeout=t,
                stream=True,
            )
            r.raise_for_status()
            return r

        try:
            resp = await loop.run_in_executor(None, _post)
        except Exception as e:
            raise TransportError(f"Streamable HTTP POST failed: {e}") from e

        # Capture Mcp-Session-Id on the initialize response.
        if self._session_id is None:
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self._session_id = sid
                # now safe to open the optional server->client stream
                if self.open_notification_stream and self._reader_task is None:
                    self._reader_task = asyncio.create_task(
                        self._open_stream(), name="streamable-http-reader"
                    )

        content_type = (resp.headers.get("Content-Type") or "").lower()
        if "text/event-stream" in content_type:
            return await self._consume_sse_response(resp, message)
        # single JSON response path
        try:
            body = await loop.run_in_executor(None, resp.content.decode, "utf-8")
            return self._load(body)
        except Exception as e:
            raise TransportError(f"Bad JSON response: {e}") from e

    async def notify(self, message: dict[str, Any]) -> None:
        self._assert_opened()
        if "id" in message:
            raise TransportError("notify() called with a message that has an id")
        assert self._session is not None
        loop = asyncio.get_running_loop()

        def _post() -> None:
            r = self._session.post(
                self.url,
                data=self._dump(message),
                headers={
                    **self._hdrs(),
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                },
                timeout=self.request_timeout,
            )
            r.raise_for_status()

        try:
            await loop.run_in_executor(None, _post)
        except Exception as e:
            raise TransportError(f"Streamable HTTP notify failed: {e}") from e

    def notifications(self) -> AsyncIterator[dict[str, Any]]:
        from .stdio import _QueueIter
        return _QueueIter(self._notifications)

    # ---- internals ---------------------------------------------------

    def _hdrs(self) -> dict[str, str]:
        h = dict(self.headers)
        if self._session_id:
            h["Mcp-Session-Id"] = self._session_id
        return h

    async def _consume_sse_response(
        self,
        resp: requests.Response,
        original: dict[str, Any],
    ) -> dict[str, Any]:
        """Read an SSE-stream response until we see the matching JSON-RPC reply.

        Progress notifications observed on the way are dispatched to the
        notifications queue.
        """
        rid = original.get("id")
        loop = asyncio.get_running_loop()
        lines = await loop.run_in_executor(None, resp.iter_lines, True)

        current_event: str | None = None
        data_lines: list[str] = []

        while True:
            try:
                line = await loop.run_in_executor(None, next, lines, None)
            except StopIteration:
                break
            if line is None:
                break
            if line == "":
                if data_lines:
                    payload = "\n".join(data_lines)
                    result = self._maybe_extract_reply(current_event or "message", payload, rid)
                    if result is not None:
                        return result
                current_event = None
                data_lines = []
                continue
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                current_event = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:"):].lstrip())

        raise TransportError("SSE stream ended without a matching reply")

    def _maybe_extract_reply(
        self,
        event: str,
        data: str,
        rid: int | str | None,
    ) -> dict[str, Any] | None:
        try:
            msg = json.loads(data)
        except json.JSONDecodeError:
            return None
        if "id" in msg and msg["id"] == rid and ("result" in msg or "error" in msg):
            return msg
        if "method" in msg and "id" not in msg:
            self._notifications.put_nowait(msg)
        return None

    async def _open_stream(self) -> None:
        """Optional server->client SSE stream via GET.

        Not every server supports GET; a 405 here is a soft failure.
        """
        assert self._session is not None
        loop = asyncio.get_running_loop()

        def _connect() -> requests.Response | None:
            r = self._session.get(
                self.url,
                headers={**self._hdrs(), "Accept": "text/event-stream"},
                stream=True,
                timeout=(self.request_timeout, None),
            )
            if r.status_code == 405:
                r.close()
                return None
            r.raise_for_status()
            return r

        try:
            resp = await loop.run_in_executor(None, _connect)
        except Exception:
            return
        if resp is None:
            return
        self._stream_response = resp

        lines = await loop.run_in_executor(None, resp.iter_lines, True)
        current_event: str | None = None
        data_lines: list[str] = []
        try:
            while True:
                try:
                    line = await loop.run_in_executor(None, next, lines, None)
                except StopIteration:
                    break
                if line is None:
                    break
                if line == "":
                    if data_lines:
                        payload = "\n".join(data_lines)
                        try:
                            msg = json.loads(payload)
                        except json.JSONDecodeError:
                            msg = None
                        if isinstance(msg, dict) and "method" in msg and "id" not in msg:
                            self._notifications.put_nowait(msg)
                    current_event = None
                    data_lines = []
                    continue
                if line.startswith(":"):
                    continue
                if line.startswith("event:"):
                    current_event = line[len("event:"):].strip()
                elif line.startswith("data:"):
                    data_lines.append(line[len("data:"):].lstrip())
        except asyncio.CancelledError:
            raise
