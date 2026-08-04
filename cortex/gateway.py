import os
import json
import time
import threading
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, Callable
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from cortex.tools.base import registry, ToolResult
from cortex.config import CONFIG_DIR, load_config


class GatewayRequestHandler(BaseHTTPRequestHandler):
    gateway_instance = None

    def do_GET(self):
        parsed = urlparse(self.path)
        
        if parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "service": "cortex-gateway"}).encode())
            return
        
        if parsed.path == "/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            status = self.gateway_instance.get_status() if self.gateway_instance else {"running": False}
            self.wfile.write(json.dumps(status).encode())
            return
        
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8') if content_length > 0 else "{}"
        
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            data = {}

        if parsed.path == "/trigger":
            self._handle_trigger(data)
        elif parsed.path == "/telegram":
            self._handle_telegram(data)
        elif parsed.path == "/discord":
            self._handle_discord(data)
        elif parsed.path == "/webhook":
            self._handle_webhook(data)
        else:
            self.send_response(404)
            self.end_headers()

    def _handle_trigger(self, data: Dict[str, Any]):
        prompt = data.get("prompt") or data.get("message") or data.get("task")
        if not prompt:
            self._send_error(400, "Missing 'prompt' field")
            return
        
        session_id = data.get("session_id", "gateway")
        auto_approve = data.get("auto_approve", True)
        
        if self.gateway_instance:
            result = self.gateway_instance.execute_task(prompt, session_id, auto_approve)
            self._send_json({"success": True, "result": result})
        else:
            self._send_error(503, "Gateway not initialized")

    def _handle_telegram(self, data: Dict[str, Any]):
        message = data.get("message", {})
        text = message.get("text", "")
        chat_id = message.get("chat", {}).get("id")
        user_id = message.get("from", {}).get("id")
        
        if not text or not chat_id:
            self._send_error(400, "Invalid Telegram payload")
            return
        
        if self.gateway_instance and self.gateway_instance.telegram_bot_token:
            if str(chat_id) not in self.gateway_instance.telegram_allowed_chats:
                self._send_json({"success": False, "error": "Chat not authorized"})
                return
            
            session_id = f"telegram-{chat_id}"
            result = self.gateway_instance.execute_task(text, session_id, auto_approve=True)
            
            self.gateway_instance._send_telegram_reply(chat_id, result)
            self._send_json({"success": True, "result": result})
        else:
            self._send_error(503, "Telegram not configured")

    def _handle_discord(self, data: Dict[str, Any]):
        content = data.get("content", "")
        channel_id = data.get("channel_id")
        user_id = data.get("author", {}).get("id")
        
        if not content or not channel_id:
            self._send_error(400, "Invalid Discord payload")
            return
        
        if self.gateway_instance and self.gateway_instance.discord_webhook_url:
            session_id = f"discord-{channel_id}"
            result = self.gateway_instance.execute_task(content, session_id, auto_approve=True)
            
            self.gateway_instance._send_discord_reply(channel_id, result)
            self._send_json({"success": True, "result": result})
        else:
            self._send_error(503, "Discord not configured")

    def _handle_webhook(self, data: Dict[str, Any]):
        prompt = data.get("prompt") or data.get("task") or json.dumps(data)
        session_id = data.get("session_id", f"webhook-{int(time.time())}")
        auto_approve = data.get("auto_approve", True)
        
        if self.gateway_instance:
            result = self.gateway_instance.execute_task(prompt, session_id, auto_approve)
            self._send_json({"success": True, "result": result, "session_id": session_id})
        else:
            self._send_error(503, "Gateway not initialized")

    def _send_json(self, data: Dict[str, Any]):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _send_error(self, code: int, message: str):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"success": False, "error": message}).encode())

    def log_message(self, format, *args):
        pass


class GatewayDaemon:
    def __init__(self, host: str = "0.0.0.0", port: int = 8080):
        self.host = host
        self.port = port
        self.server: Optional[HTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.running = False
        self.config = load_config()
        
        self.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.telegram_allowed_chats = set(
            os.getenv("TELEGRAM_ALLOWED_CHATS", "").split(",") if os.getenv("TELEGRAM_ALLOWED_CHATS") else []
        )
        self.telegram_auto_approve = os.getenv("TELEGRAM_AUTO_APPROVE","false").lower() == "true"
        self.telegram_polling = False
        self.telegram_poll_thread: Optional[threading.Thread] = None
        self.discord_webhook_url = os.getenv("DISCORD_WEBHOOK_URL")
        
        self.agent: Optional["CortexAgent"] = None
        self.sessions: Dict[str, Any] = {}

    def start(self, background: bool = True) -> ToolResult:
        if self.running:
            return ToolResult(success=False, output="", error="Gateway already running")
        
        try:
            from cortex.agent import CortexAgent
            self.agent = CortexAgent(self.config, auto_approve=True)
            
            GatewayRequestHandler.gateway_instance = self
            self.server = HTTPServer((self.host, self.port), GatewayRequestHandler)
            
            self.running = True
            self.thread = threading.Thread(target=self._run_server, daemon=True)
            self.thread.start()
            
            time.sleep(0.5)
            
            endpoints = {
                "HTTP API": f"http://{self.host}:{self.port}/trigger",
                "Health Check": f"http://{self.host}:{self.port}/health",
                "Status": f"http://{self.host}:{self.port}/status",
                "Telegram Webhook": f"http://{self.host}:{self.port}/telegram" if self.telegram_bot_token else "Not configured",
                "Discord Webhook": f"http://{self.host}:{self.port}/discord" if self.discord_webhook_url else "Not configured",
                "Generic Webhook": f"http://{self.host}:{self.port}/webhook"
            }
            
            return ToolResult(success=True, output=f"Gateway daemon started on {self.host}:{self.port}\n" + 
                             "\n".join(f"  {k}: {v}" for k, v in endpoints.items()))
        except Exception as e:
            self.running = False
            return ToolResult(success=False, output="", error=str(e))

    def _run_server(self):
        if self.server:
            self.server.serve_forever()

    def stop(self) -> ToolResult:
        if not self.running:
            return ToolResult(success=False, output="", error="Gateway not running")
        
        try:
            self.running = False
            if self.server:
                self.server.shutdown()
                self.server.server_close()
            if self.thread:
                self.thread.join(timeout=5)
            return ToolResult(success=True, output="Gateway daemon stopped")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))

    def get_status(self) -> Dict[str, Any]:
        return {
            "running": self.running,
            "polling": self.telegram_polling,
            "host": self.host,
            "port": self.port,
            "telegram_configured": bool(self.telegram_bot_token),
            "discord_configured": bool(self.discord_webhook_url),
            "active_sessions": len(self.sessions)
        }

    def execute_task(self, prompt: str, session_id: str, auto_approve: bool = True) -> str:
        try:
            if session_id not in self.sessions:
                self.sessions[session_id] = {"created": time.time(), "messages": []}
            
            self.sessions[session_id]["messages"].append({"role": "user", "content": prompt, "time": time.time()})
            
            result = self.agent.run_query(prompt)
            
            self.sessions[session_id]["messages"].append({"role": "assistant", "content": result, "time": time.time()})
            
            return result
        except Exception as e:
            return f"Error executing task: {str(e)}"

    def _send_telegram_reply(self, chat_id: int, text: str):
        if not self.telegram_bot_token:
            return
        try:
            import requests
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            requests.post(url, json={"chat_id": chat_id, "text": text[:4000]}, timeout=10)
        except Exception:
            pass

    def _send_discord_reply(self, channel_id: str, text: str):
        if not self.discord_webhook_url:
            return
        try:
            import requests
            requests.post(self.discord_webhook_url, json={"content": text[:2000]}, timeout=10)
        except Exception:
            pass

    def _poll_telegram(self):
        offset = None
        while self.telegram_polling:
            try:
                import requests
                url = f"https://api.telegram.org/bot{self.telegram_bot_token}/getUpdates"
                params = {"timeout": 25}
                if offset is not None:
                    params["offset"] = offset
                response = requests.get(url, params=params, timeout=30)
                if response.status_code != 200:
                    time.sleep(2)
                    continue
                data = response.json()
                if not data.get("ok"):
                    time.sleep(2)
                    continue
                for update in data.get("result", []):
                    offset = update["update_id"] + 1
                    message = update.get("message", {})
                    text = message.get("text", "")[:4096]
                    chat_id = message.get("chat", {}).get("id")
                    if not text or not chat_id:
                        continue
                    if str(chat_id) not in self.telegram_allowed_chats:
                        continue
                    session_id = f"telegram-{chat_id}"
                    result = self.execute_task(text, session_id, auto_approve=self.telegram_auto_approve)
                    self._send_telegram_reply(chat_id, result)
            except Exception:
                time.sleep(2)

    def start_telegram_polling(self) -> ToolResult:
        if not self.telegram_bot_token:
            return ToolResult(success=False, output="", error="Telegram token missing")
        if not self.telegram_allowed_chats:
            return ToolResult(success=False, output="", error="TELEGRAM_ALLOWED_CHATS environment variable is required for security.")
        if self.telegram_polling:
            return ToolResult(success=False, output="", error="Telegram polling already running")
        try:
            import requests
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/deleteWebhook"
            response = requests.post(
                url,
                json={"drop_pending_updates": False},
                timeout=10,
            )
            if response.status_code != 200:
                return ToolResult(success=False, output="", error=f"HTTP {response.status_code}: {response.text}")
            data = response.json()
            if not data.get("ok"):
                return ToolResult(success=False, output="", error=f"Telegram error {data.get('error_code')}: {data.get('description')}")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))

        if self.agent is None:
            try:
                from cortex.agent import CortexAgent
                self.agent = CortexAgent(self.config, auto_approve=True)
            except Exception as e:
                return ToolResult(success=False, output="", error=str(e))
        try:
            self.telegram_polling = True
            self.telegram_poll_thread = threading.Thread(target=self._poll_telegram, daemon=True)
            self.telegram_poll_thread.start()
        except Exception as e:
            self.telegram_polling = False
            return ToolResult(success=False, output="", error=str(e))
        return ToolResult(success=True, output="Telegram long-polling started")

    def stop_telegram_polling(self) -> ToolResult:
        if not self.telegram_polling:
            return ToolResult(success=False, output="", error="Telegram polling not running")

        self.telegram_polling = False
        if self.telegram_poll_thread:
            self.telegram_poll_thread.join(timeout=25)
        self.telegram_poll_thread = None
        return ToolResult(success=True, output="Telegram long-polling stopped")

_gateway_daemon: Optional[GatewayDaemon] = None


def get_gateway(host: str = "0.0.0.0", port: int = 8080) -> GatewayDaemon:
    global _gateway_daemon
    if _gateway_daemon is None:
        _gateway_daemon = GatewayDaemon(host, port)
    return _gateway_daemon


@registry.register(
    name="gateway_start",
    description="Start the Cortex Omni-Channel Gateway daemon (HTTP/Telegram/Discord/Webhook).",
    parameters={
        "type": "object",
        "properties": {
            "host": {"type": "string", "description": "Host to bind (default 0.0.0.0)."},
            "port": {"type": "integer", "description": "Port to listen on (default 8080)."}
        },
        "required": []
    },
    is_dangerous=False
)
def gateway_start(host: str = "0.0.0.0", port: int = 8080) -> ToolResult:
    gateway = get_gateway(host, port)
    return gateway.start()


@registry.register(
    name="gateway_stop",
    description="Stop the Cortex Omni-Channel Gateway daemon.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def gateway_stop() -> ToolResult:
    global _gateway_daemon
    if _gateway_daemon:
        result = _gateway_daemon.stop()
        _gateway_daemon = None
        return result
    return ToolResult(success=False, output="", error="Gateway not running")


@registry.register(
    name="gateway_status",
    description="Get status of the Cortex Omni-Channel Gateway daemon.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def gateway_status() -> ToolResult:
    global _gateway_daemon
    if _gateway_daemon:
        status = _gateway_daemon.get_status()
        output = [
            "🌐 Cortex Gateway Status:",
            f"  Running: {'✅' if status['running'] else '❌'}",
            f"  Polling: {'✅' if status['polling'] else '❌'}",
            f"  Host: {status['host']}:{status['port']}",
            f"  Telegram: {'✅ Configured' if status['telegram_configured'] else '❌ Not configured'}",
            f"  Discord: {'✅ Configured' if status['discord_configured'] else '❌ Not configured'}",
            f"  Active Sessions: {status['active_sessions']}"
        ]
        return ToolResult(success=True, output="\n".join(output))
    return ToolResult(success=True, output="Gateway not initialized")


@registry.register(
    name="gateway_trigger",
    description="Send a task to the running gateway for execution.",
    parameters={
        "type": "object",
        "properties": {
            "prompt": {"type": "string", "description": "Task prompt to execute."},
            "session_id": {"type": "string", "description": "Optional session ID (default: gateway)."},
            "auto_approve": {"type": "boolean", "description": "Auto-approve dangerous tools (default true)."}
        },
        "required": ["prompt"]
    },
    is_dangerous=False
)
def gateway_trigger(prompt: str, session_id: str = "gateway", auto_approve: bool = True) -> ToolResult:
    global _gateway_daemon
    if _gateway_daemon and _gateway_daemon.running:
        result = _gateway_daemon.execute_task(prompt, session_id, auto_approve)
        return ToolResult(success=True, output=result)
    return ToolResult(success=False, output="", error="Gateway not running. Use gateway_start first.")


@registry.register(
    name="gateway_poll_start",
    description="Start Telegram long-polling.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def gateway_poll_start() -> ToolResult:
    gateway = get_gateway()
    return gateway.start_telegram_polling()


@registry.register(
    name="gateway_poll_stop",
    description="Stop Telegram long-polling.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def gateway_poll_stop() -> ToolResult:
    gateway = get_gateway()
    return gateway.stop_telegram_polling()

