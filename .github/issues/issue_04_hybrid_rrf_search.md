# Advanced Feature: Reciprocal Rank Fusion (RRF) for Hybrid Vector + FTS5 Search

**Label:** `search`, `memory`, `advanced`  
**Difficulty:** Advanced  

### 🚀 Goal
Combine results from `cortex/memory_vector.py` (semantic search) and `cortex/memory_fts.py` (keyword BM25 search) using Reciprocal Rank Fusion (RRF) re-ranking algorithm.

### 📝 Technical Specification
- Create a unified `search_hybrid_memory(query: str, top_k: int = 10)` function
- Calculate RRF score: `score(doc) = 1 / (k + rank_vector(doc)) + 1 / (k + rank_fts(doc))`
- Return top merged results with highlighted snippets
