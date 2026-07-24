# VectorStore — `backend/tools/vectorstore.py`

## Role
In-memory (+ disk-backed) vector store for document retrieval. Used by WebsiteAgent/CompetitorAgent to index scraped content, and by GeoAgent to retrieve that content per-URL without re-scraping.

## Why Not ChromaDB / Pinecone?
ChromaDB requires compiling `chroma-hnswlib` (C++ build tools) which fails on Windows without MSVC installed. The custom numpy-based store has zero extra dependencies and is sufficient for this use case.

## Embedding: 48-dimension TF-IDF

```python
VOCAB = [
    # AI agent concepts
    "agent", "tool", "mcp", "memory", "tracing", "handoff", "guardrail", "streaming",
    "output", "rag", "vector", "knowledge", "workflow", "orchestration", "context",
    # Content types
    "tutorial", "guide", "faq", "example", "comparison", "reference", "quickstart",
    # Framework names
    "langchain", "crewai", "openai", "anthropic",
    # Technical terms
    "async", "parallel", "batch", "retry", "timeout", "webhook", "api", "sdk",
    ...48 terms total
]
```

Each word: count occurrences in text → divide by total word count → divide by log(1 + doc_count) (IDF) → L2-normalize to unit vector. Cosine similarity via numpy matrix multiplication.

## Thread Safety
`WebsiteAgent` and `CompetitorAgent` both call `store.add()` from separate threads (parallel execution). A `threading.Lock()` wraps all write operations:
```python
with self._lock:
    doc_id = f"doc_{len(self.docs)}"
    self.docs.append(...)
    self.vectors = np.array(...)
    self._save()
```

## Persistence
Saved to `./data/vectorstore.json` after every write. On next startup, pre-existing docs are loaded automatically. This means the first swarm run after `ingest.py` benefits from pre-indexed content.

## Metadata Filter
`store.search(query, k=1, filter_meta={"url": "..."})` — used by GeoAgent to retrieve a specific page's content without semantic search ambiguity.

## Also in Actian
Every document added to the local VectorStore is also stored in Actian VectorAI DB (via `orchestrator.py`). Actian is the authoritative persistent store; the local vectorstore is the fast-path for in-run retrieval.
