"""Simple numpy-based vector store for semantic search without C++ compilation."""
import json
import os
import re
import threading
import numpy as np
from typing import Optional
from config import VECTOR_STORE_PATH


def _simple_embed(text: str) -> np.ndarray:
    """
    Lightweight bag-of-words TF-IDF-style embedding.
    No model download required — fast and good enough for gap analysis.
    """
    vocab = [
        "agent", "tool", "memory", "mcp", "tracing", "handoff", "guardrail",
        "tutorial", "example", "faq", "comparison", "beginner", "advanced",
        "api", "sdk", "documentation", "guide", "reference", "concept",
        "flow", "crew", "chain", "langchain", "crewai", "openai",
        "architecture", "diagram", "migration", "integration", "auth",
        "function", "calling", "streaming", "async", "parallel", "loop",
        "knowledge", "graph", "embedding", "vector", "search", "retrieval",
        "prompt", "system", "user", "message", "context", "token",
    ]
    text_lower = text.lower()
    words = re.findall(r"\b\w+\b", text_lower)
    word_freq = {}
    for w in words:
        word_freq[w] = word_freq.get(w, 0) + 1
    total = max(len(words), 1)
    vec = np.array([word_freq.get(v, 0) / total for v in vocab], dtype=np.float32)
    # Add character n-gram features for topic diversity
    assert len(vec) == 48, f"vocab size mismatch: {len(vec)}"
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec


class VectorStore:
    def __init__(self, path: str = VECTOR_STORE_PATH):
        self.path = path
        self.docs: list[dict] = []
        self.vectors: Optional[np.ndarray] = None
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.docs = data.get("docs", [])
            if self.docs:
                self.vectors = np.array([d["vector"] for d in self.docs], dtype=np.float32)

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"docs": self.docs}, f, ensure_ascii=False)

    def add(self, text: str, metadata: dict) -> str:
        """Add a document chunk. Returns its ID."""
        vec = _simple_embed(text).tolist()
        with self._lock:
            doc_id = f"doc_{len(self.docs)}"
            self.docs.append({"id": doc_id, "text": text, "metadata": metadata, "vector": vec})
            self.vectors = np.array([d["vector"] for d in self.docs], dtype=np.float32)
            self._save()
        return doc_id

    def add_batch(self, items: list[tuple[str, dict]]):
        with self._lock:
            for text, meta in items:
                vec = _simple_embed(text).tolist()
                doc_id = f"doc_{len(self.docs)}"
                self.docs.append({"id": doc_id, "text": text, "metadata": meta, "vector": vec})
            if self.docs:
                self.vectors = np.array([d["vector"] for d in self.docs], dtype=np.float32)
            self._save()

    def search(self, query: str, k: int = 5, filter_meta: Optional[dict] = None) -> list[dict]:
        """Return top-k most similar docs."""
        if not self.docs or self.vectors is None:
            return []
        q_vec = _simple_embed(query)
        scores = self.vectors @ q_vec
        # Apply metadata filter
        filtered = [
            (i, s) for i, s in enumerate(scores)
            if filter_meta is None or all(
                self.docs[i]["metadata"].get(k) == v for k, v in filter_meta.items()
            )
        ]
        filtered.sort(key=lambda x: x[1], reverse=True)
        results = []
        for idx, score in filtered[:k]:
            doc = dict(self.docs[idx])
            doc["score"] = float(score)
            doc.pop("vector", None)
            results.append(doc)
        return results

    def clear(self):
        self.docs = []
        self.vectors = None
        self._save()

    @property
    def count(self) -> int:
        return len(self.docs)


# Global singleton
_store: Optional[VectorStore] = None


def get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store
