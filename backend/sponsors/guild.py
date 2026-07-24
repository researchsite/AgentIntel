"""Guild.ai integration — agent observability and run tracking."""
import time
import httpx
from config import GUILD_API_KEY, GUILD_ORG, GUILD_AGENT_NAME

GUILD_API_BASE = "https://api.guild.ai/v1"


class GuildMonitor:
    """
    Tracks swarm runs in Guild.ai for observability, versioning, and governance.
    Each swarm iteration = one Guild run with agent traces attached.
    """

    def __init__(self):
        self._connected = False
        self._headers = {
            "Authorization": f"Bearer {GUILD_API_KEY}",
            "Content-Type": "application/json",
            "X-Guild-Org": GUILD_ORG,
        }
        self._current_run_id: str | None = None
        if GUILD_API_KEY and not GUILD_API_KEY.startswith("your_"):
            self._try_connect()

    def _try_connect(self):
        """Verify the API key with a real lightweight call."""
        try:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    f"{GUILD_API_BASE}/runs",
                    params={"agent": GUILD_AGENT_NAME, "limit": 1},
                    headers=self._headers,
                )
                self._connected = resp.status_code < 400
                if not self._connected:
                    print(f"[Guild.ai] Auth failed: HTTP {resp.status_code}")
        except Exception as e:
            print(f"[Guild.ai] Connection check failed: {e}")
            self._connected = False

    def start_run(self, session_id: str, query: str, iteration: int) -> str | None:
        if not self._connected:
            self._current_run_id = f"local_{session_id}"
            return self._current_run_id
        try:
            payload = {
                "agent": GUILD_AGENT_NAME,
                "run_id": session_id,
                "metadata": {
                    "query": query,
                    "iteration": iteration,
                    "swarm_agents": [
                        "planner", "website_agent", "competitor_agent",
                        "knowledge_agent", "geo_agent", "gap_agent", "recommendation_agent"
                    ],
                },
                "status": "running",
                "started_at": time.time(),
            }
            with httpx.Client(timeout=8) as client:
                resp = client.post(f"{GUILD_API_BASE}/runs", json=payload, headers=self._headers)
                if resp.status_code < 300:
                    self._current_run_id = resp.json().get("run_id", session_id)
                    return self._current_run_id
        except Exception:
            pass
        self._current_run_id = session_id
        return session_id

    def log_agent_event(self, agent_name: str, event: str, data: dict):
        if not self._connected or not self._current_run_id:
            return
        try:
            with httpx.Client(timeout=5) as client:
                client.post(
                    f"{GUILD_API_BASE}/runs/{self._current_run_id}/events",
                    json={"agent": agent_name, "event": event, "data": data, "timestamp": time.time()},
                    headers=self._headers,
                )
        except Exception:
            pass

    def complete_run(self, result_summary: dict, quality_score: float):
        if not self._connected or not self._current_run_id:
            return
        try:
            with httpx.Client(timeout=8) as client:
                client.patch(
                    f"{GUILD_API_BASE}/runs/{self._current_run_id}",
                    json={
                        "status": "completed",
                        "completed_at": time.time(),
                        "metrics": {
                            "quality_score": quality_score,
                            "recommendations_count": result_summary.get("recommendations_count", 0),
                            "gaps_found": result_summary.get("gaps_found", 0),
                            "avg_geo_score": result_summary.get("avg_geo_score", 0),
                        },
                    },
                    headers=self._headers,
                )
        except Exception:
            pass

    def get_run_history(self, limit: int = 10) -> list[dict]:
        if not self._connected:
            return []
        try:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    f"{GUILD_API_BASE}/runs",
                    params={"agent": GUILD_AGENT_NAME, "limit": limit},
                    headers=self._headers,
                )
                if resp.status_code < 300:
                    return resp.json().get("runs", [])
        except Exception:
            pass
        return []

    @property
    def is_connected(self) -> bool:
        return self._connected


_monitor: GuildMonitor | None = None


def get_monitor() -> GuildMonitor:
    global _monitor
    if _monitor is None:
        _monitor = GuildMonitor()
    return _monitor
