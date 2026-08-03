from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import List, Dict, Any
import json
import asyncio
import uvicorn
from pathlib import Path

from cortex.config import load_config
from cortex.tools import registry
from cortex.agent import CortexAgent
from cortex.agent_manager import agent_manager
from cortex.memory_fts import fts_memory
from cortex.memory_vector import vector_memory
from cortex.mcp.client import mcp_manager

app = FastAPI(title="Cortex Dashboard", version="1.0.0")

# Templates
TEMPLATES_DIR = Path(__file__).parent.parent / "ui" / "templates"
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Active WebSocket connections
active_connections: List[WebSocket] = []


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: Dict[str, Any]):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass


manager = ConnectionManager()


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    config = load_config()
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "model": config.default_model,
        "provider": config.default_provider
    })


@app.get("/api/status")
async def get_status():
    config = load_config()
    return {
        "model": config.default_model,
        "provider": config.default_provider,
        "tools_count": len(registry.list_tools()),
        "mcp_servers": len(mcp_manager.list_mcp_servers()),
        "agent_sessions": agent_manager.get_status()["total_sessions"],
        "memory_entries": fts_memory.get_stats()["total_entries"],
        "vector_memories": len(vector_memory.memories)
    }


@app.get("/api/tools")
async def get_tools():
    tools = registry.list_tools()
    return [{
        "name": t.name,
        "description": t.description,
        "dangerous": t.is_dangerous
    } for t in tools]


@app.get("/api/agents")
async def get_agents():
    sessions = agent_manager.list_worktrees()
    return [{
        "id": s.id,
        "name": s.name,
        "branch": s.branch,
        "state": s.state,
        "path": s.path,
        "model": s.model,
        "created_at": s.created_at
    } for s in sessions]


@app.get("/api/memory")
async def get_memory():
    stats = fts_memory.get_stats()
    return {
        "fts_entries": stats["total_entries"],
        "sessions": stats["unique_sessions"],
        "vector_count": len(vector_memory.memories)
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            # Echo back for now - can handle chat messages here
            await websocket.send_json({"type": "echo", "data": data})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.post("/api/chat")
async def chat_endpoint(request: Request):
    data = await request.json()
    message = data.get("message", "")
    if not message:
        return {"error": "No message provided"}
    
    # Run agent query
    config = load_config()
    agent = CortexAgent(config, auto_approve=True)
    # For now, just return a placeholder
    return {"response": f"Received: {message}"}


def start_dashboard(host: str = "0.0.0.0", port: int = 8080):
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    start_dashboard()