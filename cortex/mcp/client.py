import os
import json
import subprocess
import threading
import asyncio
import atexit
from pathlib import Path
from typing import Dict, Any, List, Optional
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult
from cortex.ui.display import console

MCP_CONFIG_FILE = CONFIG_DIR / "mcp_servers.json"

class MCPClientManager:
    def __init__(self):
        self.servers: Dict[str, Dict[str, Any]] = {}
        self.processes: Dict[str, subprocess.Popen] = {}
        self._load_config()
        atexit.register(self.cleanup)

    def _load_config(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if not MCP_CONFIG_FILE.exists():
            default_config = {
                "mcpServers": {
                    "sample_server": {
                        "command": "node",
                        "args": ["server.js"],
                        "env": {}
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
            status = "running" if name in self.processes else "configured"
            result.append({
                "name": name,
                "command": cfg.get("command", ""),
                "args": cfg.get("args", []),
                "status": status
            })
        return result

    def add_server(self, name: str, command: str, args: List[str] = None, env: Dict[str, str] = None) -> bool:
        self.servers[name] = {
            "command": command,
            "args": args or [],
            "env": env or {}
        }
        self.save_config()
        return True

    def remove_server(self, name: str) -> bool:
        if name in self.servers:
            del self.servers[name]
            self.save_config()
            return True
        return False

    def start_server(self, name: str) -> bool:
        if name not in self.servers:
            return False
        if name in self.processes:
            return True

        cfg = self.servers[name]
        cmd = [cfg["command"]] + cfg.get("args", [])
        env = os.environ.copy()
        env.update(cfg.get("env", {}))

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                bufsize=1
            )
            self.processes[name] = proc
            threading.Thread(target=self._read_stdout, args=(name, proc), daemon=True).start()
            threading.Thread(target=self._read_stderr, args=(name, proc), daemon=True).start()
            self._initialize_connection(name, proc)
            return True
        except Exception as e:
            console.print(f"[red]Failed to start MCP server '{name}': {e}[/red]")
            return False

    def _initialize_connection(self, name: str, proc: subprocess.Popen):
        init_msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "cortex", "version": "1.0.0"}
            }
        }
        proc.stdin.write(json.dumps(init_msg) + "\n")
        proc.stdin.flush()

    def _read_stdout(self, name: str, proc: subprocess.Popen):
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                if msg.get("id") == 1 and "result" in msg:
                    self._fetch_tools(name, proc)
            except Exception:
                pass

    def _read_stderr(self, name: str, proc: subprocess.Popen):
        for line in proc.stderr:
            console.print(f"[dim][MCP:{name}] {line.strip()}[/dim]")

    def _fetch_tools(self, name: str, proc: subprocess.Popen):
        tools_msg = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {}
        }
        proc.stdin.write(json.dumps(tools_msg) + "\n")
        proc.stdin.flush()

        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                if msg.get("id") == 2 and "result" in msg:
                    tools = msg["result"].get("tools", [])
                    self._register_mcp_tools(name, tools)
                    break
            except Exception:
                pass

    def _register_mcp_tools(self, server_name: str, tools: List[Dict[str, Any]]):
        for tool in tools:
            full_name = f"mcp_{server_name}_{tool['name']}"
            params = tool.get("inputSchema", {"type": "object", "properties": {}})

            def make_executor(srv=server_name, tname=tool['name']):
                def execute(**kwargs) -> ToolResult:
                    return self._call_mcp_tool(srv, tname, kwargs)
                return execute

            registry.register(
                name=full_name,
                description=f"[MCP:{server_name}] {tool.get('description', '')}",
                parameters=params,
                is_dangerous=False
            )(make_executor())

    def _call_mcp_tool(self, server_name: str, tool_name: str, args: Dict[str, Any]) -> ToolResult:
        if server_name not in self.processes:
            return ToolResult(success=False, output="", error=f"MCP server '{server_name}' not running")

        proc = self.processes[server_name]
        call_id = 3
        call_msg = {
            "jsonrpc": "2.0",
            "id": call_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": args}
        }
        proc.stdin.write(json.dumps(call_msg) + "\n")
        proc.stdin.flush()

        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                if msg.get("id") == call_id:
                    if "result" in msg:
                        content = msg["result"].get("content", [])
                        output = "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
                        return ToolResult(success=True, output=output)
                    elif "error" in msg:
                        return ToolResult(success=False, output="", error=msg["error"].get("message", "Unknown error"))
            except Exception:
                pass

        return ToolResult(success=False, output="", error="No response from MCP server")

    def stop_server(self, name: str) -> bool:
        if name in self.processes:
            proc = self.processes[name]
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            del self.processes[name]
            return True
        return False

    def cleanup(self):
        for name in list(self.processes.keys()):
            self.stop_server(name)


mcp_manager = MCPClientManager()


@registry.register(
    name="list_mcp_servers",
    description="List all Model Context Protocol (MCP) servers configured in Cortex.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def list_mcp_servers_tool() -> ToolResult:
    try:
        servers = mcp_manager.list_mcp_servers()
        if not servers:
            return ToolResult(success=True, output="No MCP servers configured in ~/.cortex/mcp_servers.json")
        lines = ["🔌 Configured MCP Servers:"]
        for s in servers:
            lines.append(f"  • **{s['name']}** ({s['command']} {' '.join(s['args'])}) — {s['status']}")
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="add_mcp_server",
    description="Add a new MCP server configuration.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name."},
            "command": {"type": "string", "description": "Command to run (e.g., 'node', 'python')."},
            "args": {"type": "array", "items": {"type": "string"}, "description": "Command arguments."},
            "env": {"type": "object", "description": "Environment variables."}
        },
        "required": ["name", "command"]
    },
    is_dangerous=False
)
def add_mcp_server_tool(name: str, command: str, args: List[str] = None, env: Dict[str, str] = None) -> ToolResult:
    try:
        mcp_manager.add_server(name, command, args, env)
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
        "required": ["name"]
    },
    is_dangerous=False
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
    description="Start an MCP server and register its tools.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Server name to start."}
        },
        "required": ["name"]
    },
    is_dangerous=False
)
def start_mcp_server_tool(name: str) -> ToolResult:
    try:
        if mcp_manager.start_server(name):
            return ToolResult(success=True, output=f"Started MCP server '{name}' and registered its tools")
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
        "required": ["name"]
    },
    is_dangerous=False
)
def stop_mcp_server_tool(name: str) -> ToolResult:
    try:
        if mcp_manager.stop_server(name):
            return ToolResult(success=True, output=f"Stopped MCP server '{name}'")
        return ToolResult(success=False, output="", error=f"Server '{name}' not running")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))