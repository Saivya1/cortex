"""Stdio transport for MCP (default, works today).

Wraps a subprocess that speaks newline-delimited JSON-RPC 2.0 on
stdin/stdout. This is a strict refactoring of the pattern already used
in ``cortex/mcp/client.py.MCPClientManager`` — no behavioural change,
just extracted behind ``TransportInterface`` so the client can be made
transport-agnostic in a follow-up PR.
"""
from __future__ import annotations

import asyncio
import json
import os
from typing import Any, AsyncIterator

from .base import TransportInterface, TransportError


class StdioTransport(TransportInterface):
    kind = "stdio"

    def __init__(
        self,
        command: str,
        args: list[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        super().__init__()
        self.command = command
        self.args = list(args or [])
        self.env = dict(env or {})
        self._proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._pending: dict[int | str, asyncio.Future[dict[str, Any]]] = {}
        self._notifications: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    # ---- lifecycle ---------------------------------------------------

    async def open(self) -> None:
        if self._opened:
            raise TransportError("StdioTransport already opened")
        merged_env = os.environ.copy()
        merged_env.update(self.env)
        self._proc = await asyncio.create_subprocess_exec(
            self.command,
            *self.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=merged_env,
        )
        self._opened = True
        self._reader_task = asyncio.create_task(self._read_loop(), name="stdio-reader")

    async def close(self) -> None:
        if not self._opened or self._closed:
            self._closed = True
            return
        self._closed = True
        # cancel outstanding requests
        for fut in self._pending.values():
            if not fut.done():
                fut.set_exception(TransportError("StdioTransport closed"))
        self._pending.clear()
        if self._reader_task:
            self._reader_task.cancel()
        if self._proc:
            try:
                self._proc.terminate()
                await asyncio.wait_for(self._proc.wait(), timeout=5.0)
            except (asyncio.TimeoutError, ProcessLookupError):
                if self._proc.returncode is None:
                    self._proc.kill()

    # ---- JSON-RPC surface -------------------------------------------

    async def request(
        self,
        message: dict[str, Any],
        *,
        timeout: float | None = 30.0,
    ) -> dict[str, Any]:
        self._assert_opened()
        rid = message.get("id")
        if rid is None:
            raise TransportError("request() called with a message that has no id")
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._pending[rid] = fut
        await self._write(message)
        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        finally:
            self._pending.pop(rid, None)

    async def notify(self, message: dict[str, Any]) -> None:
        self._assert_opened()
        if "id" in message:
            raise TransportError("notify() called with a message that has an id")
        await self._write(message)

    def notifications(self) -> AsyncIterator[dict[str, Any]]:
        return _QueueIter(self._notifications)

    # ---- internals ---------------------------------------------------

    async def _write(self, message: dict[str, Any]) -> None:
        assert self._proc and self._proc.stdin
        self._proc.stdin.write(self._dump(message) + b"\n")
        await self._proc.stdin.drain()

    async def _read_loop(self) -> None:
        assert self._proc and self._proc.stdout
        try:
            while True:
                line = await self._proc.stdout.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                self._dispatch(msg)
        except asyncio.CancelledError:
            raise

    def _dispatch(self, msg: dict[str, Any]) -> None:
        if "id" in msg and ("result" in msg or "error" in msg):
            fut = self._pending.pop(msg["id"], None)
            if fut and not fut.done():
                fut.set_result(msg)
        elif "method" in msg and "id" not in msg:
            # notification from server
            self._notifications.put_nowait(msg)
        # server-initiated requests (method + id) are unsupported in v1


class _QueueIter:
    """Turn an asyncio.Queue into an async iterator."""

    def __init__(self, q: asyncio.Queue) -> None:
        self._q = q

    def __aiter__(self) -> "_QueueIter":
        return self

    async def __anext__(self) -> dict[str, Any]:
        return await self._q.get()
