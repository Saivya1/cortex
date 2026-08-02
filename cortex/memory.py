import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
from cortex.config import CONFIG_DIR

MEMORY_DIR = CONFIG_DIR / "memory"
MEMORY_DB = MEMORY_DIR / "memory.db"

class MemoryManager:
    def __init__(self):
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(MEMORY_DB), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()

        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                tokens INTEGER DEFAULT 0,
                model TEXT DEFAULT ''
            )
        """)

        # Memories table (persistent facts)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                importance INTEGER DEFAULT 1,
                source_session TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_accessed DATETIME DEFAULT CURRENT_TIMESTAMP,
                access_count INTEGER DEFAULT 0
            )
        """)

        # User profiles table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE NOT NULL,
                value TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                confidence REAL DEFAULT 0.5,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Token usage table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS token_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                model TEXT NOT NULL,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                cost_usd REAL DEFAULT 0.0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes for FTS-like search
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_conv_session ON conversations(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_conv_timestamp ON conversations(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_memory_category ON memories(category)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_token_session ON token_usage(session_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_token_timestamp ON token_usage(timestamp)")

        self.conn.commit()

    def add_conversation(self, session_id: str, role: str, content: str, tokens: int = 0, model: str = "") -> int:
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO conversations (session_id, role, content, tokens, model) VALUES (?, ?, ?, ?, ?)",
            (session_id, role, content, tokens, model)
        )
        self.conn.commit()
        return cursor.lastrowid

    def search_conversations(self, query: str, session_id: str = None, limit: int = 20) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()

        if session_id:
            cursor.execute("""
                SELECT * FROM conversations
                WHERE session_id = ? AND content LIKE ?
                ORDER BY timestamp DESC LIMIT ?
            """, (session_id, f"%{query}%", limit))
        else:
            cursor.execute("""
                SELECT * FROM conversations
                WHERE content LIKE ?
                ORDER BY timestamp DESC LIMIT ?
            """, (f"%{query}%", limit))

        return [dict(row) for row in cursor.fetchall()]

    def get_session_history(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM conversations
            WHERE session_id = ?
            ORDER BY timestamp ASC LIMIT ?
        """, (session_id, limit))
        return [dict(row) for row in cursor.fetchall()]

    def add_memory(self, content: str, category: str = "general", importance: int = 1, source_session: str = "") -> int:
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO memories (content, category, importance, source_session) VALUES (?, ?, ?, ?)",
            (content, category, importance, source_session)
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_memories(self, category: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        if category:
            cursor.execute("""
                SELECT * FROM memories
                WHERE category = ?
                ORDER BY importance DESC, last_accessed DESC LIMIT ?
            """, (category, limit))
        else:
            cursor.execute("""
                SELECT * FROM memories
                ORDER BY importance DESC, last_accessed DESC LIMIT ?
            """, (limit,))
        return [dict(row) for row in cursor.fetchall()]

    def search_memories(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM memories
            WHERE content LIKE ?
            ORDER BY importance DESC LIMIT ?
        """, (f"%{query}%", limit))
        rows = [dict(row) for row in cursor.fetchall()]
        # Update access count
        for row in rows:
            cursor.execute(
                "UPDATE memories SET last_accessed = CURRENT_TIMESTAMP, access_count = access_count + 1 WHERE id = ?",
                (row['id'],)
            )
        self.conn.commit()
        return rows

    def add_user_profile(self, key: str, value: str, category: str = "general", confidence: float = 0.5):
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO user_profiles (key, value, category, confidence)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value = excluded.value,
                category = excluded.category,
                confidence = excluded.confidence,
                updated_at = CURRENT_TIMESTAMP
        """, (key, value, category, confidence))
        self.conn.commit()

    def get_user_profile(self, category: str = None) -> Dict[str, str]:
        cursor = self.conn.cursor()
        if category:
            cursor.execute("SELECT key, value FROM user_profiles WHERE category = ?", (category,))
        else:
            cursor.execute("SELECT key, value FROM user_profiles")
        return {row['key']: row['value'] for row in cursor.fetchall()}

    def record_token_usage(self, session_id: str, model: str, input_tokens: int, output_tokens: int, cost_usd: float = 0.0):
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO token_usage (session_id, model, input_tokens, output_tokens, cost_usd) VALUES (?, ?, ?, ?, ?)",
            (session_id, model, input_tokens, output_tokens, cost_usd)
        )
        self.conn.commit()

    def get_token_stats(self, days: int = 7) -> Dict[str, Any]:
        cursor = self.conn.cursor()
        since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        cursor.execute("""
            SELECT
                model,
                SUM(input_tokens) as total_input,
                SUM(output_tokens) as total_output,
                SUM(cost_usd) as total_cost,
                COUNT(*) as request_count
            FROM token_usage
            WHERE timestamp >= ?
            GROUP BY model
        """, (since,))

        by_model = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT
                DATE(timestamp) as date,
                SUM(input_tokens + output_tokens) as total_tokens,
                SUM(cost_usd) as daily_cost
            FROM token_usage
            WHERE timestamp >= ?
            GROUP BY DATE(timestamp)
            ORDER BY date DESC
        """, (since,))

        daily = [dict(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT SUM(input_tokens + output_tokens) as total, SUM(cost_usd) as total_cost
            FROM token_usage WHERE timestamp >= ?
        """, (since,))

        summary = dict(cursor.fetchone())

        return {
            "by_model": by_model,
            "daily": daily,
            "summary": summary,
            "period_days": days
        }

    def get_active_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT
                session_id,
                COUNT(*) as message_count,
                MAX(timestamp) as last_active,
                SUM(tokens) as total_tokens
            FROM conversations
            GROUP BY session_id
            ORDER BY last_active DESC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]

    def close(self):
        self.conn.close()


memory_manager = MemoryManager()
