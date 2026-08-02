import sqlite3
import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from cortex.tools.base import registry, ToolResult
from cortex.config import CONFIG_DIR

FTS_DB_FILE = CONFIG_DIR / "memory_fts.db"

class FTSMemoryIndex:
    def __init__(self):
        self.conn = None
        self._init_db()

    def _get_connection(self):
        if self.conn is None:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(str(FTS_DB_FILE), check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
        return self.conn

    def _init_db(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS fts_memory USING fts5(
                session_id,
                role,
                content,
                timestamp,
                metadata,
                tokenize='porter unicode61'
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS memory_metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp REAL NOT NULL,
                metadata TEXT,
                fts_rowid INTEGER,
                FOREIGN KEY(fts_rowid) REFERENCES fts_memory(rowid)
            )
        """)
        
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_session_id ON memory_metadata(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON memory_metadata(timestamp)")
        
        conn.commit()

    def add_entry(self, session_id: str, role: str, content: str, metadata: Dict[str, Any] = None) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        timestamp = time.time()
        meta_json = json.dumps(metadata or {})
        
        cursor.execute(
            "INSERT INTO memory_metadata (session_id, role, content, timestamp, metadata) VALUES (?, ?, ?, ?, ?)",
            (session_id, role, content, timestamp, meta_json)
        )
        rowid = cursor.lastrowid
        
        cursor.execute(
            "INSERT INTO fts_memory (rowid, session_id, role, content, timestamp, metadata) VALUES (?, ?, ?, ?, ?, ?)",
            (rowid, session_id, role, content, str(int(timestamp)), meta_json)
        )
        
        conn.commit()
        return rowid

    def search(self, query: str, session_id: Optional[str] = None, limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if session_id:
            cursor.execute("""
                SELECT m.session_id, m.role, m.content, m.timestamp, m.metadata,
                       snippet(fts_memory, 2, '[', ']', '...', 32) as snippet
                FROM fts_memory f
                JOIN memory_metadata m ON m.fts_rowid = f.rowid
                WHERE fts_memory MATCH ? AND m.session_id = ?
                ORDER BY rank
                LIMIT ? OFFSET ?
            """, (query, session_id, limit, offset))
        else:
            cursor.execute("""
                SELECT m.session_id, m.role, m.content, m.timestamp, m.metadata,
                       snippet(fts_memory, 2, '[', ']', '...', 32) as snippet
                FROM fts_memory f
                JOIN memory_metadata m ON m.fts_rowid = f.rowid
                WHERE fts_memory MATCH ?
                ORDER BY rank
                LIMIT ? OFFSET ?
            """, (query, limit, offset))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "session_id": row["session_id"],
                "role": row["role"],
                "content": row["content"],
                "timestamp": row["timestamp"],
                "metadata": json.loads(row["metadata"]) if row["metadata"] else {},
                "snippet": row["snippet"]
            })
        return results

    def get_session_entries(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT session_id, role, content, timestamp, metadata
            FROM memory_metadata
            WHERE session_id = ?
            ORDER BY timestamp ASC
            LIMIT ?
        """, (session_id, limit))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "session_id": row["session_id"],
                "role": row["role"],
                "content": row["content"],
                "timestamp": row["timestamp"],
                "metadata": json.loads(row["metadata"]) if row["metadata"] else {}
            })
        return results

    def get_stats(self) -> Dict[str, Any]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) as total FROM memory_metadata")
        total = cursor.fetchone()["total"]
        
        cursor.execute("SELECT COUNT(DISTINCT session_id) as sessions FROM memory_metadata")
        sessions = cursor.fetchone()["sessions"]
        
        cursor.execute("SELECT MIN(timestamp) as oldest, MAX(timestamp) as newest FROM memory_metadata")
        times = cursor.fetchone()
        
        return {
            "total_entries": total,
            "unique_sessions": sessions,
            "oldest_entry": times["oldest"],
            "newest_entry": times["newest"],
            "db_path": str(FTS_DB_FILE)
        }

    def clear_session(self, session_id: str) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM fts_memory WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM memory_metadata WHERE session_id = ?", (session_id,))
        
        conn.commit()
        return cursor.rowcount

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None


fts_memory = FTSMemoryIndex()


@registry.register(
    name="search_fts_memory",
    description="Perform high-speed SQLite FTS5 full-text search across past conversation logs and tool outputs.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query (supports FTS5 syntax: quotes for phrases, * for prefix, AND/OR/NOT)."},
            "session_id": {"type": "string", "description": "Optional session ID to limit search scope."},
            "limit": {"type": "integer", "description": "Maximum results to return (default 20)."},
            "offset": {"type": "integer", "description": "Results offset for pagination (default 0)."}
        },
        "required": ["query"]
    },
    is_dangerous=False
)
def search_fts_memory(query: str, session_id: str = None, limit: int = 20, offset: int = 0) -> ToolResult:
    try:
        results = fts_memory.search(query, session_id, limit, offset)
        if not results:
            return ToolResult(success=True, output=f"No FTS5 matches found for '{query}'.")
        
        output_lines = [f"🔍 FTS5 Search Results for '{query}' ({len(results)} matches):\n"]
        for r in results:
            ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["timestamp"]))
            output_lines.append(f"**[{r['session_id']}] {r['role']} @ {ts}**")
            output_lines.append(f"> {r['snippet']}\n")
        
        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="fts_memory_stats",
    description="Get statistics about the FTS5 memory index.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def fts_memory_stats() -> ToolResult:
    try:
        stats = fts_memory.get_stats()
        output = [
            "📊 FTS5 Memory Index Statistics:",
            f"  Total Entries: {stats['total_entries']}",
            f"  Unique Sessions: {stats['unique_sessions']}",
            f"  Oldest Entry: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stats['oldest_entry'])) if stats['oldest_entry'] else 'N/A'}",
            f"  Newest Entry: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stats['newest_entry'])) if stats['newest_entry'] else 'N/A'}",
            f"  Database: {stats['db_path']}"
        ]
        return ToolResult(success=True, output="\n".join(output))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="clear_fts_session",
    description="Clear all FTS5 entries for a specific session.",
    parameters={
        "type": "object",
        "properties": {
            "session_id": {"type": "string", "description": "Session ID to clear."}
        },
        "required": ["session_id"]
    },
    is_dangerous=True
)
def clear_fts_session(session_id: str) -> ToolResult:
    try:
        count = fts_memory.clear_session(session_id)
        return ToolResult(success=True, output=f"Cleared {count} FTS5 entries for session '{session_id}'.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))