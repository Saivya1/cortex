import json
import asyncio
import subprocess
from typing import Dict, Any, List, Optional, Callable
from pathlib import Path
from cortex.config import CONFIG_DIR

MCP_DIR = CONFIG_DIR / "mcp"

class MCPServer:
    def __init__(self, name: str, command: str, args: List[str] = None, env: Dict[str, str] = None):
        self.name = name
        self.command = command
        self.args = args or []
        self.env = env or {}
        self.process: Optional[subprocess.Popen] = None
        self.tools: List[Dict[str, Any]] = []
        self.initialized = False

    def start(self) -> bool:
        try:
            cmd = [self.command] + self.args
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**subprocess.os.environ, **self.env},
                cwd=str(MCP_DIR) if MCP_DIR.exists() else None
            )
            return True
        except Exception as e:
            print(f"Failed to start MCP server {self.name}: {e}")
            return False

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process = None
            self.initialized = False

    def send_request(self, method: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        if not self.process:
            return {"error": "Server not running"}

        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params or {}
        }

        try:
            self.process.stdin.write((json.dumps(request) + "\n").encode())
            self.process.stdin.flush()
            response = self.process.stdout.readline()
            return json.loads(response) if response else {"error": "No response"}
        except Exception as e:
            return {"error": str(e)}

    def initialize(self) -> bool:
        if not self.start():
            return False

        result = self.send_request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "cortex", "version": "0.1.0"}
        })

        if "error" not in result:
            self.initialized = True
            return True
        return False

    def list_tools(self) -> List[Dict[str, Any]]:
        if not self.initialized:
            return []

        result = self.send_request("tools/list")
        if "result" in result and "tools" in result["result"]:
            self.tools = result["result"]["tools"]
        return self.tools

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return self.send_request("tools/call", {
            "name": tool_name,
            "arguments": arguments
        })


class MCPManager:
    def __init__(self):
        self.servers: Dict[str, MCPServer] = {}
        self.config_file = MCP_DIR / "servers.json"
        self.load_config()

    def load_config(self):
        if self.config_file.exists():
            try:
                with open(self.config_file) as f:
                    config = json.load(f)
                for name, cfg in config.get("servers", {}).items():
                    self.servers[name] = MCPServer(
                        name=name,
                        command=cfg.get("command", ""),
                        args=cfg.get("args", []),
                        env=cfg.get("env", {})
                    )
            except Exception:
                pass

    def save_config(self):
        MCP_DIR.mkdir(parents=True, exist_ok=True)
        config = {
            "servers": {
                name: {
                    "command": server.command,
                    "args": server.args,
                    "env": server.env
                }
                for name, server in self.servers.items()
            }
        }
        with open(self.config_file, "w") as f:
            json.dump(config, f, indent=2)

    def add_server(self, name: str, command: str, args: List[str] = None, env: Dict[str, str] = None):
        server = MCPServer(name, command, args, env)
        self.servers[name] = server
        self.save_config()

    def remove_server(self, name: str):
        if name in self.servers:
            self.servers[name].stop()
            del self.servers[name]
            self.save_config()

    def start_all(self):
        for server in self.servers.values():
            server.initialize()

    def stop_all(self):
        for server in self.servers.values():
            server.stop()

    def get_all_tools(self) -> List[Dict[str, Any]]:
        all_tools = []
        for server in self.servers.values():
            tools = server.list_tools()
            for tool in tools:
                tool["_mcp_server"] = server.name
                all_tools.append(tool)
        return all_tools

    def call_tool(self, server_name: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        server = self.servers.get(server_name)
        if not server:
            return {"error": f"Server {server_name} not found"}
        return server.call_tool(tool_name, arguments)


mcp_manager = MCPManager()
