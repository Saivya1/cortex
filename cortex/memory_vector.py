import json
from pathlib import Path
from typing import List, Dict, Any
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult

VECTOR_MEMORY_FILE = CONFIG_DIR / "vector_memory.json"

class VectorMemoryEngine:
    def __init__(self):
        self.memories: List[Dict[str, Any]] = []
        self._load()

    def _load(self):
        if VECTOR_MEMORY_FILE.exists():
            try:
                with open(VECTOR_MEMORY_FILE, "r", encoding="utf-8") as f:
                    self.memories = json.load(f)
            except Exception:
                self.memories = []

    def _save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(VECTOR_MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self.memories, f, indent=2)

    def add_memory(self, content: str, category: str = "general") -> None:
        self.memories.append({
            "content": content,
            "category": category,
            "words": set(content.lower().split())
        })
        # Save without set object
        serializable = [{"content": m["content"], "category": m["category"]} for m in self.memories]
        with open(VECTOR_MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2)

    def search_semantic(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        query_words = set(query.lower().split())
        scored = []
        for m in self.memories:
            m_words = set(m["content"].lower().split())
            intersection = query_words.intersection(m_words)
            score = len(intersection)
            if score > 0:
                scored.append((score, m))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_k]]

vector_memory = VectorMemoryEngine()

@registry.register(
    name="remember_fact",
    description="Store a long-term memory or key project decision in Cortex vector memory.",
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
        vector_memory.add_memory(fact, category)
        return ToolResult(success=True, output=f"Successfully saved to vector memory: '{fact}'")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="recall_memories",
    description="Search long-term vector memory for relevant past decisions or facts.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query."}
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
        output = "\n".join(f"• [{m.get('category', 'general')}] {m['content']}" for m in results)
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
