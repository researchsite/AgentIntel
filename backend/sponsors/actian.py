"""
Actian VectorAI DB integration — Qdrant-compatible REST API.

Actian VectorAI DB exposes a Qdrant-compatible REST API on port 6573.
No username/password required for local installs.
Collections = named vector namespaces (e.g. 'agentintel').
"""
import json
import time
from typing import Optional
import httpx
from config import ACTIAN_HOST, ACTIAN_PORT, ACTIAN_DB, ACTIAN_API_KEY

VECTOR_DIM = 48  # must match tools/vectorstore.py vocabulary size (48-word vocab)


class ActianStore:
    """
    Stores documentation chunks and swarm results in Actian VectorAI DB.
    Uses the Qdrant-compatible REST API — no extra SDK needed.
    """

    def __init__(self):
        self._base = f"http://{ACTIAN_HOST}:{ACTIAN_PORT}"
        self._collection = ACTIAN_DB
        self._headers = {"Content-Type": "application/json"}
        if ACTIAN_API_KEY:
            self._headers["api-key"] = ACTIAN_API_KEY
        self._connected = False
        self._point_counter = int(time.time() * 1000)  # unique IDs
        self._result_counter = 0
        self._try_connect()

    def _try_connect(self):
        try:
            with httpx.Client(timeout=5) as client:
                r = client.get(f"{self._base}/collections", headers=self._headers)
                if r.status_code == 200:
                    self._connected = True
                    self._ensure_collection()
        except Exception as e:
            print(f"[Actian] Cannot connect to {self._base}: {e}")

    def _ensure_collection(self):
        """Create the agentintel collection if it doesn't exist."""
        try:
            with httpx.Client(timeout=8) as client:
                # Check if collection exists
                r = client.get(f"{self._base}/collections/{self._collection}", headers=self._headers)
                if r.status_code == 200:
                    return  # already exists

                # Create collection with our vector dimension
                payload = {
                    "vectors": {
                        "size": VECTOR_DIM,
                        "distance": "Cosine",
                    }
                }
                r = client.put(
                    f"{self._base}/collections/{self._collection}",
                    json=payload,
                    headers=self._headers,
                )
                if r.status_code in (200, 201):
                    print(f"[Actian] Created collection '{self._collection}'")
        except Exception as e:
            print(f"[Actian] Could not ensure collection: {e}")

    def store_chunk(self, chunk_id: str, source: str, url: str, title: str,
                    content: str, chunk_type: str = "page"):
        """Store a documentation chunk with its embedding vector."""
        if not self._connected:
            return

        from tools.vectorstore import _simple_embed
        vec = _simple_embed(content[:1000]).tolist()
        self._point_counter += 1

        point = {
            "id": self._point_counter,
            "vector": vec,
            "payload": {
                "chunk_id": chunk_id,
                "source": source,
                "url": url,
                "title": title,
                "content": content[:2000],
                "chunk_type": chunk_type,
                "created_at": time.time(),
            },
        }
        try:
            with httpx.Client(timeout=10) as client:
                client.put(
                    f"{self._base}/collections/{self._collection}/points",
                    json={"points": [point]},
                    headers=self._headers,
                )
        except Exception:
            pass

    def store_result(self, session_id: str, iteration: int, query: str,
                     result: dict, quality_score: float):
        """Store a complete swarm result summary."""
        if not self._connected:
            return

        from tools.vectorstore import _simple_embed
        vec = _simple_embed(query).tolist()
        self._result_counter += 1

        point = {
            "id": int(time.time() * 1000) + self._result_counter,
            "vector": vec,
            "payload": {
                "type": "swarm_result",
                "session_id": session_id,
                "iteration": iteration,
                "query": query,
                "quality_score": quality_score,
                "recommendations_count": len(result.get("recommendations", [])),
                "gaps_found": len(result.get("gaps", [])),
                "avg_geo_score": result.get("avg_geo_score", 0),
                "executive_summary": result.get("executive_summary", "")[:500],
                "created_at": time.time(),
            },
        }
        try:
            with httpx.Client(timeout=10) as client:
                client.put(
                    f"{self._base}/collections/{self._collection}/points",
                    json={"points": [point]},
                    headers=self._headers,
                )
        except Exception:
            pass

    def search(self, query: str, k: int = 5) -> list[dict]:
        """Semantic search across stored chunks."""
        if not self._connected:
            return []
        from tools.vectorstore import _simple_embed
        vec = _simple_embed(query).tolist()
        try:
            with httpx.Client(timeout=10) as client:
                r = client.post(
                    f"{self._base}/collections/{self._collection}/points/search",
                    json={"vector": vec, "limit": k, "with_payload": True},
                    headers=self._headers,
                )
                if r.status_code == 200:
                    return r.json().get("result", [])
        except Exception:
            pass
        return []

    def get_recent_results(self, limit: int = 5) -> list[dict]:
        """Retrieve the most recent swarm results by scrolling the collection."""
        if not self._connected:
            return []
        try:
            with httpx.Client(timeout=10) as client:
                r = client.post(
                    f"{self._base}/collections/{self._collection}/points/scroll",
                    json={
                        "filter": {"must": [{"key": "type", "match": {"value": "swarm_result"}}]},
                        "limit": limit,
                        "with_payload": True,
                        "order_by": {"key": "created_at", "direction": "desc"},
                    },
                    headers=self._headers,
                )
                if r.status_code == 200:
                    points = r.json().get("result", {}).get("points", [])
                    return [p["payload"] for p in points]
        except Exception:
            pass
        return []

    def collection_info(self) -> dict:
        """Get collection stats (for health check)."""
        if not self._connected:
            return {}
        try:
            with httpx.Client(timeout=5) as client:
                r = client.get(
                    f"{self._base}/collections/{self._collection}",
                    headers=self._headers,
                )
                if r.status_code == 200:
                    return r.json().get("result", {})
        except Exception:
            pass
        return {}

    @property
    def is_connected(self) -> bool:
        return self._connected


_store: Optional[ActianStore] = None


def get_actian() -> ActianStore:
    global _store
    if _store is None:
        _store = ActianStore()
    return _store
