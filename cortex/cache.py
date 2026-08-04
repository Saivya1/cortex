import os
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Optional, Dict, Any
from cortex.config import CONFIG_DIR

CACHE_DB_FILE = CONFIG_DIR / "prompt_cache.db"


class ResponseCacheManager:
    """
    High-Performance LLM Prompt/Response Cache & Token Saver.
    Caches model responses in SQLite DB to prevent duplicate token consumption.
    Saves 100% of input/output tokens on repeated queries and identical prompt contexts.
    """
    def __init__(self):
        self.enabled = True
        self._init_db()

    def _init_db(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(CACHE_DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS prompt_cache (
                    prompt_hash TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    messages_json TEXT NOT NULL,
                    response_json TEXT NOT NULL,
                    tokens_saved INTEGER DEFAULT 0,
                    hits INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def _hash_request(self, provider: str, model: str, messages: list, system_instruction: str = "") -> str:
        raw_str = f"{provider}:{model}:{system_instruction}:{json.dumps(messages, sort_keys=True)}"
        return hashlib.sha256(raw_str.encode('utf-8')).hexdigest()

    def get_cached_response(self, provider: str, model: str, messages: list, system_instruction: str = "") -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        
        prompt_hash = self._hash_request(provider, model, messages, system_instruction)
        with sqlite3.connect(CACHE_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT response_json, hits FROM prompt_cache WHERE prompt_hash = ?",
                (prompt_hash,)
            )
            row = cursor.fetchone()
            if row:
                resp_json, hits = row[0], row[1]
                # Update hits and last_accessed timestamp
                cursor.execute(
                    "UPDATE prompt_cache SET hits = hits + 1, last_accessed = CURRENT_TIMESTAMP WHERE prompt_hash = ?",
                    (prompt_hash,)
                )
                conn.commit()
                try:
                    res_data = json.loads(resp_json)
                    res_data["cached"] = True
                    return res_data
                except Exception:
                    return None
        return None

    def cache_response(self, provider: str, model: str, messages: list, response: Dict[str, Any], system_instruction: str = "", tokens_saved: int = 0):
        if not self.enabled:
            return
        
        prompt_hash = self._hash_request(provider, model, messages, system_instruction)
        resp_json = json.dumps(response)
        msg_json = json.dumps(messages)

        with sqlite3.connect(CACHE_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO prompt_cache 
                (prompt_hash, provider, model, messages_json, response_json, tokens_saved)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (prompt_hash, provider, model, msg_json, resp_json, tokens_saved))
            conn.commit()

    def get_cache_stats(self) -> Dict[str, Any]:
        with sqlite3.connect(CACHE_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*), SUM(hits), SUM(tokens_saved) FROM prompt_cache")
            row = cursor.fetchone()
            total_entries = row[0] if row and row[0] else 0
            total_hits = row[1] if row and row[1] else 0
            tokens_saved = row[2] if row and row[2] else 0

            return {
                "enabled": self.enabled,
                "cached_prompts": total_entries,
                "cache_hits": total_hits,
                "estimated_tokens_saved": tokens_saved,
                "db_file": str(CACHE_DB_FILE)
            }

    def clear_cache(self) -> int:
        with sqlite3.connect(CACHE_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM prompt_cache")
            conn.commit()
            return cursor.rowcount


response_cache = ResponseCacheManager()
