"""MCP client manager — refactored to consume ``cortex.mcp.transports``.

This is the follow-up to PR #27 (which added the transport abstraction alongside
the existing client). ``MCPClientManager`` now delegates every wire-level
operation to a ``TransportInterface`` instance, giving Cortex first-class
support for stdio (existing), SSE (MCP 2024-11-05), and Streamable HTTP
(MCP 2025-03-26) transports with a single code path.

Backwards compatibility
-----------------------

Existing ``~/.cortex/mcp_servers.json`` entries with a ``command`` field and no
``transport`` field are inferred as stdio and behave exactly as before. No
changes to existing tool executors, no changes to public tool names.

Extended config schema
----------------------

Each server entry may now carry ``transport``, ``url``, and ``headers`` fields
in addition to ``command``, ``args``, ``env``. See
``cortex/mcp/transports/factory.py`` for the exact schema.

Architecture
------------

A single asyncio event loop runs in a background daemon thread (started lazily
on first ``start_server`` call). All transport operations are async and run
on that loop; the synchronous public methods (``start_server``,
``_call_mcp_tool``, ``stop_server``, ...) schedule coroutines on the loop and
block the caller thread until they complete. This preserves the sync-facing
tool executor contract expected by ``cortex.tools.base.registry``.
"""
from __future__ import annotations

import asyncio
import atexit
import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from cortex.config import CONFIG_DIR
from cortex.mcp.transports import (
    TransportInterface,
    TransportError,
    make_transport,
)
from cortex.tools.base import registry, ToolResult
from cortex.ui.display import console

MCP_CONFIG_FILE = CONFIG_DIR / "mcp_servers.json"


class MCPClientManager:
    def __init__(self):
        self.servers: Dict[str, Dict[str, Any]] = {}
        # transport per active server (replaces self.processes)
        self.transports: Dict[str, TransportInterface] = {}

        # Background asyncio loop lifecycle
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        self._loop_lock = threading.Lock()

        self._load_config()
        atexit.register(self.cleanup)

    # ------------------------------------------------------------------ config

    def _load_config(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if not MCP_CONFIG_FILE.exists():
            default_config = {
                "mcpServers": {
                    "sample_server": {
                        "command": "node",
                        "args": ["server.js"],
                        "env": {},
                    }
                }
            }
            with open(MCP_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(default_config, f, indent=2)

        try:
            with open(MCP_CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.servers = data.get("mcpServers", {})
        except Exception:
            self.servers = {}

    def save_config(self):
        with open(MCP_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"mcpServers": self.servers}, f, indent=2)

    def list_mcp_servers(self) -> List[Dict[str, Any]]:
        result = []
        for name, cfg in self.servers.items():
            status = "running" if name in self.transports else "configured"
            kind = cfg.get("transport") or ("stdio" if "command" in cfg else "sse" if "url" in cfg else "unknown")
            result.append(
                {
                    "name": name,
                    "transport": kind,
                    "command": cfg.get("command", ""),
                    "args": cfg.get("args", []),
                    "url": cfg.get("url", ""),
                    "status": status,
                }
            )
        return result

    def add_server(
        self,
        name: str,
        command: str | None = None,
        args: List[str] | None = None,
        env: Dict[str, str] | None = None,
        *,
        transport: str | None = None,
        url: str | None = None,
        headers: Dict[str, str] | None = None,
    ) -> bool:
        """Add or overwrite a server config entry.

        Backwards compatible: calling with ``command`` alone yields a stdio
        entry. Passing ``url`` (with optional ``transport``) yields a network
        transport entry.
        """
        cfg: Dict[str, Any] = {}
        if command is not None:
            cfg["command"] = command
            cfg["args"] = args or []
            cfg["env"] = env or {}
        if url is not None:
            cfg["url"] = url
            if headers is not None:
                cfg["headers"] = headers
        if transport is not None:
            cfg["transport"] = transport
        if not cfg:
            return False
        self.servers[name] = cfg
        self.save_config()
        return True

    def remove_server(self, name: str) -> bool:
        if name in self.servers:
            # stop first if running
            if name in self.transports:
                self.stop_server(name)
            del self.servers[name]
            self.save_config()
            return True
        return False

    # ---------------------------------------------------------------- runtime

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        with self._loop_lock:
            if self._loop is not None and self._loop.is_running():
                return self._loop
            loop = asyncio.new_event_loop()

            def _runner() -> None:
                asyncio.set_event_loop(loop)
                try:
                    loop.run_forever()
                finally:
                    loop.close()

            t = threading.Thread(target=_runner, daemon=True, name="mcp-loop")
            t.start()
            self._loop = loop
            self._loop_thread = t
            return loop

    def _sync(self, coro, *, timeout: float = 30.0):
        """Schedule ``coro`` on the background loop and block for its result."""
        loop = self._ensure_loop()
        fut = asyncio.run_coroutine_threadsafe(coro, loop)
        return fut.result(timeout=timeout)

    def start_server(self, name: str) -> bool:
        if name not in self.servers:
            return False
        if name in self.transports:
            return True

        cfg = self.servers[name]
        try:
            transport = make_transport(cfg)
        except TransportError as e:
            console.print(f"[red]Failed to configure MCP transport for '{name}': {e}[/red]")
            return False

        try:
            self._sync(transport.open(), timeout=15.0)
        except Exception as e:
            console.print(f"[red]Failed to open MCP transport for '{name}': {e}[/red]")
            try:
                self._sync(transport.close(), timeout=5.0)
            except Exception:
                pass
            return False

        self.transports[name] = transport

        # Handshake + register tools synchronously so the tool registry is
        # populated by the time this method returns.
        try:
            self._sync(self._handshake_and_register(name, transport), timeout=20.0)
        except Exception as e:
            console.print(f"[red]MCP handshake failed for '{name}': {e}[/red]")
            try:
                self._sync(transport.close(), timeout=5.0)
            except Exception:
                pass
            del self.transports[name]
            return False

        return True

    async def _handshake_and_register(self, name: str, transport: TransportInterface) -> None:
        init_msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "cortex", "version": "1.0.0"},
            },
        }
        await transport.request(init_msg, timeout=10.0)

        # Emit the notifications/initialized event per MCP spec.
        await transport.notify(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}
        )

        list_msg = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        }
        list_reply = await transport.request(list_msg, timeout=10.0)
        tools = (list_reply.get("result") or {}).get("tools", [])
        self._register_mcp_tools(name, tools)

    def _register_mcp_tools(self, server_name: str, tools: List[Dict[str, Any]]):
        for tool in tools:
            full_name = f"mcp_{server_name}_{tool['name']}"
            params = tool.get("inputSchema", {"type": "object", "properties": {}})

            def make_executor(srv=server_name, tname=tool["name"]):
                def execute(**kwargs) -> ToolResult:
                    return self._call_mcp_tool(srv, tname, kwargs)

                return execute

            registry.register(
                name=full_name,
                description=f"[MCP:{server_name}] {tool.get('description', '')}",
                parameters=params,
                is_dangerous=False,
            )(make_executor())

    def _call_mcp_tool(
        self,
        server_name: str,
        tool_name: str,
        args: Dict[str, Any],
    ) -> ToolResult:
        transport = self.transports.get(server_name)
        if transport is None:
            return ToolResult(
                success=False,
                output="",
                error=f"MCP server '{server_name}' not running",
            )

        # Give each tools/call a unique id so overlapping calls don't collide.
        call_id = f"tool-{server_name}-{tool_name}-{id(args)}"
        call_msg = {
            "jsonrpc": "2.0",
            "id": call_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": args},
        }

        try:
            reply = self._sync(transport.request(call_msg, timeout=60.0), timeout=65.0)
        except Exception as e:
            return ToolResult(success=False, output="", error=f"MCP call failed: {e}")

        if "error" in reply:
            return ToolResult(
                success=False,
                output="",
                error=(reply["error"] or {}).get("message", "Unknown error"),
            )
        content = (reply.get("result") or {}).get("content", []) or []
        output = "\n".join(
            c.get("text", "") for c in content if c.get("type") == "text"
        )
        return ToolResult(success=True, output=output)

    def stop_server(self, name: str) -> bool:
        transport = self.transports.get(name)
        if transport is None:
            return False
        try:
            self._sync(transport.close(), timeout=5.0)
        except Exception:
            pass
        del self.transports[name]
        return True

    def cleanup(self):
        for name in list(self.transports.keys()):
            self.stop_server(name)
        # Stop the loop if it was started
        if self._loop is not None and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)


mcp_manager = MCPClientManager()


@registry.register(
    name="list_mcp_servers",
    description="List all Model Context Protocol (MCP) servers configured in Cortex.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False,
)
def list_mcp_servers_tool() -> ToolResult:
    try:
        servers = mcp_manager.list_mcp_servers()
        if not servers:
            return ToolResult(
                success=True,
                output="No MCP servers configured in ~/.cortex/mcp_servers.json",
            )
        lines = ["\U0001F50C Configured MCP Servers:"]
        for s in servers:
            addr = s["url"] or f"{s['command']} {' '.join(s['args'])}".strip()
            lines.append(
                f"  • **{s['name']}** [{s['transport']}] {addr} — {s['status']}"
            )
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="add_mcp_server",
    description=(
        "Add a new MCP server configuration. Supports stdio (command+args), "
        "SSE (url + transport='sse'), and Streamable HTTP "
        "(url + transport='streamable-http')."
    ),
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name."},
            "command": {"type": "string", "description": "Command to run (stdio transport)."},
            "args": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Command arguments (stdio transport).",
            },
            "env": {"type": "object", "description": "Environment variables (stdio transport)."},
            "transport": {
                "type": "string",
                "enum": ["stdio", "sse", "streamable-http"],
                "description": "Explicit transport kind (optional; inferred otherwise).",
            },
            "url": {
                "type": "string",
                "description": "Server URL for sse / streamable-http transports.",
            },
            "headers": {
                "type": "object",
                "description": "HTTP headers for sse / streamable-http transports.",
            },
        },
        "required": ["name"],
    },
    is_dangerous=False,
)
def add_mcp_server_tool(
    name: str,
    command: str | None = None,
    args: List[str] | None = None,
    env: Dict[str, str] | None = None,
    transport: str | None = None,
    url: str | None = None,
    headers: Dict[str, str] | None = None,
) -> ToolResult:
    try:
        ok = mcp_manager.add_server(
            name,
            command=command,
            args=args,
            env=env,
            transport=transport,
            url=url,
            headers=headers,
        )
        if not ok:
            return ToolResult(
                success=False,
                output="",
                error="Provide at least one of 'command' or 'url'.",
            )
        return ToolResult(success=True, output=f"Added MCP server '{name}'")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="remove_mcp_server",
    description="Remove an MCP server configuration.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name to remove."}
        },
        "required": ["name"],
    },
    is_dangerous=False,
)
def remove_mcp_server_tool(name: str) -> ToolResult:
    try:
        if mcp_manager.remove_server(name):
            return ToolResult(success=True, output=f"Removed MCP server '{name}'")
        return ToolResult(success=False, output="", error=f"Server '{name}' not found")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="start_mcp_server",
    description="Start an MCP server (stdio / sse / streamable-http) and register its tools.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name to start."}
        },
        "required": ["name"],
    },
    is_dangerous=False,
)
def start_mcp_server_tool(name: str) -> ToolResult:
    try:
        if mcp_manager.start_server(name):
            return ToolResult(
                success=True,
                output=f"Started MCP server '{name}' and registered its tools",
            )
        return ToolResult(success=False, output="", error=f"Failed to start server '{name}'")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="stop_mcp_server",
    description="Stop a running MCP server.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name to stop."}
        },
        "required": ["name"],
    },
    is_dangerous=False,
)
def stop_mcp_server_tool(name: str) -> ToolResult:
    try:
        if mcp_manager.stop_server(name):
            return ToolResult(success=True, output=f"Stopped MCP server '{name}'")
        return ToolResult(success=False, output="", error=f"Server '{name}' not running")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
