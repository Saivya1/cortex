import time
import threading
import atexit
from typing import List, Dict, Any, Optional
from cortex.config import load_config
from cortex.memory_fts import fts_memory
from cortex.memory_vector import vector_memory
from cortex.tools.base import registry, ToolResult

class MemoryConsolidationEngine:
    def __init__(self):
        self.config = load_config()
        self.running = False
        self.daemon_thread = None

    def consolidate_session(self, session_id: str = "default") -> int:
        stats = fts_memory.get_stats()
        total_entries = stats.get("total_entries", 0)
        if total_entries == 0:
            return 0

        # Extract entries for this session
        entries = fts_memory.get_session_entries(session_id)
        facts = []
        for entry in entries:
            content = entry.get("content", "")
            role = entry.get("role", "")
            if content and len(content) > 10:
                facts.append({
                    "session_id": session_id,
                    "role": role,
                    "content": content,
                    "timestamp": entry.get("timestamp"),
                    "summary": content[:200] + ("..." if len(content) > 200 else "")
                })

        # Create summary facts
        summary_fact = f"Session '{session_id}' consolidated at {time.strftime('%Y-%m-%d %H:%M:%S')}. Total interactions: {total_entries}. Key activities: {len(facts)} messages."
        vector_memory.add_memory(summary_fact, category="consolidation")

        # Add individual key facts
        count = 0
        for fact in facts[:5]:
            fact_text = f"[{fact['session_id']}] {fact['role']}: {fact['summary']}"
            vector_memory.add_memory(fact_text, category="session_fact")
            count += 1

        return count + 1

    def start_daemon(self, interval: int = 300):
        """Start background memory consolidation daemon."""
        if self.running:
            return
        self.running = True
        def daemon_loop():
            while self.running:
                try:
                    stats = fts_memory.get_stats()
                    sessions = stats.get("unique_sessions", 0)
                    for sid in [f"session_{i}" for i in range(sessions)]:
                        if self.running:
                            self.consolidate_session(sid)
                except Exception:
                    pass
                for _ in range(interval):
                    if not self.running:
                        break
                    time.sleep(1)
        self.daemon_thread = threading.Thread(target=daemon_loop, daemon=True)
        self.daemon_thread.start()

    def stop_daemon(self):
        self.running = False
        if self.daemon_thread:
            self.daemon_thread.join(timeout=2)


consolidation_engine = MemoryConsolidationEngine()


@registry.register(
    name="consolidate_memories",
    description="Run automatic background memory consolidation to extract key facts into long-term vector memory.",
    parameters={
        "type": "object",
        "properties": {
            "session_id": {"type": "string", "description": "Session ID to consolidate (default 'default')."}
        },
        "required": []
    },
    is_dangerous=False
)
def consolidate_memories_tool(session_id: str = "default") -> ToolResult:
    try:
        count = consolidation_engine.consolidate_session(session_id)
        return ToolResult(
            success=True,
            output=f"🧠 Memory Consolidation complete! Created {count} consolidated memory facts for session '{session_id}'."
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="start_memory_daemon",
    description="Start the background memory consolidation daemon that periodically summarizes session data.",
    parameters={
        "type": "object",
        "properties": {
            "interval": {"type": "integer", "description": "Consolidation interval in seconds (default 300)."}
        },
        "required": []
    },
    is_dangerous=False
)
def start_memory_daemon_tool(interval: int = 300) -> ToolResult:
    try:
        consolidation_engine.start_daemon(interval)
        return ToolResult(success=True, output=f"🧠 Memory consolidation daemon started with interval {interval}s.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="stop_memory_daemon",
    description="Stop the background memory consolidation daemon.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def stop_memory_daemon_tool() -> ToolResult:
    try:
        consolidation_engine.stop_daemon()
        return ToolResult(success=True, output="Memory consolidation daemon stopped.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))