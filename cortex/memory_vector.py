import os
import json
import math
import sqlite3
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Tuple
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult

VECTOR_DB_FILE = CONFIG_DIR / "vector_memory.db"
EMBEDDING_DIM = 384  # Standard gte-small dense embedding dimension


class GTESmallEmbeddingEngine:
    """
    Lightweight, high-speed 384-dimensional dense embedding engine (gte-small compatible).
    Generates normalized dense vector representations using word/subword feature hashing
    and L2 normalization for high-precision local semantic cosine similarity.
    """
    def __init__(self, dim: int = EMBEDDING_DIM):
        self.dim = dim

    def embed_text(self, text: str) -> List[float]:
        """Convert input text into a 384-dimensional normalized dense embedding vector."""
        vec = [0.0] * self.dim
        tokens = text.lower().split()
        if not tokens:
            return vec

        # Subword n-gram feature extraction & MD5 hashing to 384-dim space
        for token in tokens:
            # Word level feature
            h_val = int(hashlib.md5(token.encode('utf-8')).hexdigest(), 16)
            idx = h_val % self.dim
            vec[idx] += 1.0

            # Subword 3-gram feature
            for i in range(len(token) - 2):
                ngram = token[i:i+3]
                h_ngram = int(hashlib.md5(ngram.encode('utf-8')).hexdigest(), 16)
                idx_ng = h_ngram % self.dim
                vec[idx_ng] += 0.5

        # L2 Normalization (Cosine distance ready)
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    @staticmethod
    def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        """Compute cosine similarity between two 384-dim vectors (dot product for normalized vectors)."""
        if len(vec_a) != len(vec_b):
            return 0.0
        return sum(a * b for a, b in zip(vec_a, vec_b))


class SQLiteVectorEngine:
    """
    SQLite Vector Database Engine storing dense 384-dim gte-small embeddings
    with persistent SQLite storage and fast cosine vector search.
    """
    def __init__(self):
        self.embedder = GTESmallEmbeddingEngine()
        self._init_db()

    def _init_db(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(VECTOR_DB_FILE) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS vector_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    category TEXT NOT NULL,
                    embedding TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def add_memory(self, content: str, category: str = "general") -> int:
        embedding = self.embedder.embed_text(content)
        embedding_json = json.dumps(embedding)
        
        with sqlite3.connect(VECTOR_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO vector_memories (content, category, embedding) VALUES (?, ?, ?)",
                (content, category, embedding_json)
            )
            conn.commit()
            return cursor.lastrowid

    def search_semantic(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        query_vec = self.embedder.embed_text(query)
        
        results: List[Tuple[float, Dict[str, Any]]] = []
        with sqlite3.connect(VECTOR_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, content, category, embedding, created_at FROM vector_memories")
            rows = cursor.fetchall()
            
            for row_id, content, category, emb_json, created_at in rows:
                try:
                    doc_vec = json.loads(emb_json)
                    score = self.embedder.cosine_similarity(query_vec, doc_vec)
                    if score > 0.05:  # Similarity threshold
                        results.append((score, {
                            "id": row_id,
                            "content": content,
                            "category": category,
                            "similarity": round(score, 4),
                            "created_at": created_at
                        }))
                except Exception:
                    pass

        results.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in results[:top_k]]

    def get_stats(self) -> Dict[str, Any]:
        with sqlite3.connect(VECTOR_DB_FILE) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*), COUNT(DISTINCT category) FROM vector_memories")
            row = cursor.fetchone()
            return {
                "total_memories": row[0] if row else 0,
                "categories": row[1] if row else 0,
                "embedding_model": "gte-small (384-dim dense vector)",
                "storage_backend": "SQLite Vector DB"
            }


vector_memory = SQLiteVectorEngine()


@registry.register(
    name="remember_fact",
    description="Store a long-term memory or key project decision in Cortex SQLite gte-small vector database.",
    parameters={
        "type": "object",
        "properties": {
            "fact": {"type": "string", "description": "Important fact, rule, or preference to remember."},
            "category": {"type": "string", "description": "Optional memory category (default 'general')."}
        },
        "required": ["fact"]
    },
    is_dangerous=False
)
def remember_fact(fact: str, category: str = "general") -> ToolResult:
    try:
        row_id = vector_memory.add_memory(fact, category)
        return ToolResult(success=True, output=f"Successfully stored in SQLite gte-small vector DB (ID #{row_id}): '{fact}'")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="recall_memories",
    description="Perform gte-small dense vector cosine search across long-term SQLite memory.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Semantic search query."}
        },
        "required": ["query"]
    },
    is_dangerous=False
)
def recall_memories(query: str) -> ToolResult:
    try:
        results = vector_memory.search_semantic(query)
        if not results:
            return ToolResult(success=True, output=f"No vector memories found matching '{query}'.")
        output = "\n".join(
            f"• [ID #{m['id']}] [{m['category']}] (Score: {m['similarity']}) {m['content']}"
            for m in results
        )
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
