import sqlite3
import time
from typing import List, Dict, Any
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult

FTS_DB_PATH = CONFIG_DIR / "fts_memory.db"

class FTSMemoryEngine:
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(FTS_DB_PATH), check_same_thread=False)
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS conversation_fts USING fts5(
                session_id,
                role,
                content,
                timestamp
            );
        """)
        self.conn.commit()

    def index_message(self, session_id: str, role: str, content: str):
        try:
            cursor = self.conn.cursor()
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                "INSERT INTO conversation_fts (session_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (session_id, role, content, timestamp)
            )
            self.conn.commit()
        except Exception:
            pass

    def search_fts(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            cursor = self.conn.cursor()
            clean_query = query.replace("'", "''")
            cursor.execute(
                "SELECT session_id, role, content, timestamp FROM conversation_fts WHERE conversation_fts MATCH ? ORDER BY rank LIMIT ?",
                (clean_query, limit)
            )
            rows = cursor.fetchall()
            results = []
            for r in rows:
                results.append({
                    "session_id": r[0],
                    "role": r[1],
                    "content": r[2],
                    "timestamp": r[3]
                })
            return results
        except Exception:
            return []

fts_memory = FTSMemoryEngine()

@registry.register(
    name="search_fts_memory",
    description="Perform high-speed SQLite FTS5 full-text search across past conversation logs and tool outputs.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Full-text search query."}
        },
        "required": ["query"]
    },
    is_dangerous=False
)
def search_fts_memory(query: str) -> ToolResult:
    try:
        results = fts_memory.search_fts(query)
        if not results:
            return ToolResult(success=True, output=f"No FTS5 search results matching '{query}'.")
        output = "\n".join(f"• [{r['timestamp']}] ({r['role']}): {r['content'][:150]}" for r in results)
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
