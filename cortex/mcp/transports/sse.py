"""SSE transport for MCP (2024-11-05 spec).

The 2024-11-05 revision of the Model Context Protocol specifies SSE as a
two-endpoint dance:

1. The client opens a long-lived ``GET`` on the SSE URL.
2. The server's very first SSE event is named ``endpoint`` and its data
   payload is the URL (relative or absolute) to POST client-to-server
   messages against.
3. From that point on, client-to-server JSON-RPC requests are ``POST``ed
   to the endpoint URL, and server-to-client JSON-RPC responses /
   notifications arrive as SSE ``message`` events on the open GET.

This file implements that dance using the stdlib + ``requests`` (already
a Cortex dependency). Real projects may want ``httpx`` for async HTTP,
but we keep the dependency footprint at zero delta.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator
from urllib.parse import urljoin

import requests

from .base import TransportInterface, TransportError


class SSETransport(TransportInterface):
    kind = "sse"

    def __init__(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        connect_timeout: float = 10.0,
    ) -> None:
        super().__init__()
        self.sse_url = url
        self.messages_url: str | None = None
        self.headers = dict(headers or {})
        self.connect_timeout = connect_timeout

        self._session: requests.Session | None = None
        self._sse_response: requests.Response | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._pending: dict[int | str, asyncio.Future[dict[str, Any]]] = {}
        self._notifications: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._endpoint_ready: asyncio.Event = asyncio.Event()

    # ---- lifecycle ---------------------------------------------------

    async def open(self) -> None:
        if self._opened:
            raise TransportError("SSETransport already opened")
        self._session = requests.Session()
        loop = asyncio.get_running_loop()

        def _connect() -> requests.Response:
            hdrs = {"Accept": "text/event-stream"}
            hdrs.update(self.headers)
            r = self._session.get(
                self.sse_url,
                stream=True,
                headers=hdrs,
                timeout=(self.connect_timeout, None),
            )
            r.raise_for_status()
            return r

        try:
            self._sse_response = await loop.run_in_executor(None, _connect)
        except Exception as e:
            raise TransportError(f"SSE connect failed: {e}") from e

        self._opened = True
        self._reader_task = asyncio.create_task(self._read_loop(), name="sse-reader")

        # Wait for the initial ``endpoint`` event before returning.
        try:
            await asyncio.wait_for(self._endpoint_ready.wait(), timeout=self.connect_timeout)
        except asyncio.TimeoutError as e:
            await self.close()
            raise TransportError("SSE server did not emit endpoint event") from e

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for fut in self._pending.values():
            if not fut.done():
                fut.set_exception(TransportError("SSETransport closed"))
        self._pending.clear()
        if self._reader_task:
            self._reader_task.cancel()
        if self._sse_response:
            try:
                self._sse_response.close()
            except Exception:
                pass
        if self._session:
            try:
                self._session.close()
            except Exception:
                pass

    # ---- JSON-RPC surface -------------------------------------------

    async def request(
        self,
        message: dict[str, Any],
        *,
        timeout: float | None = 30.0,
    ) -> dict[str, Any]:
        self._assert_opened()
        if not self.messages_url:
            raise TransportError("SSE endpoint URL not yet received")
        rid = message.get("id")
        if rid is None:
            raise TransportError("request() called with a message that has no id")
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._pending[rid] = fut
        await self._post_message(message)
        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        finally:
            self._pending.pop(rid, None)

    async def notify(self, message: dict[str, Any]) -> None:
        self._assert_opened()
        if "id" in message:
            raise TransportError("notify() called with a message that has an id")
        await self._post_message(message)

    def notifications(self) -> AsyncIterator[dict[str, Any]]:
        from .stdio import _QueueIter
        return _QueueIter(self._notifications)

    # ---- internals ---------------------------------------------------

    async def _post_message(self, message: dict[str, Any]) -> None:
        assert self._session and self.messages_url
        loop = asyncio.get_running_loop()
        hdrs = {"Content-Type": "application/json"}
        hdrs.update(self.headers)

        def _post() -> None:
            r = self._session.post(
                self.messages_url,
                data=self._dump(message),
                headers=hdrs,
                timeout=self.connect_timeout,
            )
            r.raise_for_status()

        try:
            await loop.run_in_executor(None, _post)
        except Exception as e:
            raise TransportError(f"SSE POST failed: {e}") from e

    async def _read_loop(self) -> None:
        assert self._sse_response
        loop = asyncio.get_running_loop()

        def _iter_lines():
            # returns a blocking generator; we drive it from a thread
            return self._sse_response.iter_lines(decode_unicode=True)

        lines = await loop.run_in_executor(None, _iter_lines)

        current_event: str | None = None
        data_lines: list[str] = []

        try:
            while True:
                # step the blocking iterator in a thread
                try:
                    line = await loop.run_in_executor(None, next, lines, None)
                except StopIteration:
                    break
                if line is None:
                    break
                if line == "":
                    # dispatch
                    if data_lines:
                        payload = "\n".join(data_lines)
                        self._handle_event(current_event or "message", payload)
                    current_event = None
                    data_lines = []
                    continue
                if line.startswith(":"):
                    # comment / keep-alive
                    continue
                if line.startswith("event:"):
                    current_event = line[len("event:"):].strip()
                elif line.startswith("data:"):
                    data_lines.append(line[len("data:"):].lstrip())
        except asyncio.CancelledError:
            raise

    def _handle_event(self, event: str, data: str) -> None:
        if event == "endpoint":
            # spec: data is the messages URL, possibly relative
            self.messages_url = urljoin(self.sse_url, data.strip())
            self._endpoint_ready.set()
            return
        if event == "message":
            try:
                msg = json.loads(data)
            except json.JSONDecodeError:
                return
            if "id" in msg and ("result" in msg or "error" in msg):
                fut = self._pending.pop(msg["id"], None)
                if fut and not fut.done():
                    fut.set_result(msg)
            elif "method" in msg and "id" not in msg:
                self._notifications.put_nowait(msg)
        # unknown event names are ignored per SSE spec
