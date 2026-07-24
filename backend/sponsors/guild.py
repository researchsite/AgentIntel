"""Guild.ai integration — session-based run tracking via Guild workspace.

Auth: Bearer token (GUILD_API_KEY from device-flow login)
API base: https://app.guild.ai/api  (not api.guild.ai/v1 — that DNS doesn't exist)

Endpoints (from @guildai/cli v0.17.0 source):
  GET  /me/sessions                            list all user sessions
  POST /workspaces/{workspace}/sessions        create session
       body: {"session_type": "chat", "initial_prompt": "..."}
  POST /sessions/{id}/events                   send user message
       body: {"content": "...", "mode": "text"}
  GET  /sessions/{id}/events                   list session events
"""
import time
import httpx
from config import GUILD_API_KEY, GUILD_WORKSPACE, GUILD_AGENT_NAME

GUILD_API_BASE = "https://app.guild.ai/api"


class GuildMonitor:
    """
    Tracks swarm runs in Guild.ai as workspace sessions.
    Each swarm iteration = one Guild chat session with agent step messages.
    """

    def __init__(self):
        self._connected = False
        self._headers = {
            "Authorization": f"Bearer {GUILD_API_KEY}",
            "Content-Type": "application/json",
        }
        self._session_id: str | None = None
        if GUILD_API_KEY and not GUILD_API_KEY.startswith("your_"):
            self._try_connect()

    def _try_connect(self):
        try:
            with httpx.Client(timeout=8) as client:
                resp = client.get(
                    f"{GUILD_API_BASE}/me/sessions",
                    headers=self._headers,
                )
                self._connected = resp.status_code < 400
                if not self._connected:
                    print(f"[Guild.ai] Auth failed: HTTP {resp.status_code}")
                else:
                    print(f"[Guild.ai] Connected to workspace: {GUILD_WORKSPACE}")
        except Exception as e:
            print(f"[Guild.ai] Connection check failed: {e}")
            self._connected = False

    def start_run(self, session_id: str, query: str, iteration: int) -> str | None:
        if not self._connected:
            self._session_id = f"local_{session_id}"
            return self._session_id
        try:
            prompt = (
                f"AgentIntel swarm run #{iteration} | id={session_id}\n"
                f"Query: {query[:300]}\n"
                f"Agents: planner, website, competitor, knowledge, geo, gap, recommendation"
            )
            with httpx.Client(timeout=10) as client:
                resp = client.post(
                    f"{GUILD_API_BASE}/workspaces/{GUILD_WORKSPACE}/sessions",
                    json={"session_type": "chat", "initial_prompt": prompt},
                    headers=self._headers,
                )
                if resp.status_code < 300:
                    self._session_id = resp.json().get("id", session_id)
                    print(f"[Guild.ai] Session created: {self._session_id[:8]}...")
                    return self._session_id
                else:
                    print(f"[Guild.ai] Session create failed: {resp.status_code} {resp.text[:200]}")
        except Exception as e:
            print(f"[Guild.ai] start_run error: {e}")
        self._session_id = session_id
        return session_id

    def log_agent_event(self, agent_name: str, event: str, data: dict):
        if not self._connected or not self._session_id:
            return
        if self._session_id.startswith("local_"):
            return
        try:
            content = f"[{agent_name}] {event}"
            if data:
                import json
                content += f": {json.dumps(data)[:400]}"
            with httpx.Client(timeout=5) as client:
                client.post(
                    f"{GUILD_API_BASE}/sessions/{self._session_id}/events",
                    json={"content": content, "mode": "text"},
                    headers=self._headers,
                )
        except Exception:
            pass

    def complete_run(self, result_summary: dict, quality_score: float):
        if not self._connected or not self._session_id:
            return
        if self._session_id.startswith("local_"):
            return
        try:
            content = (
                f"Swarm complete. Quality score: {quality_score:.2f} | "
                f"Recommendations: {result_summary.get('recommendations_count', 0)} | "
                f"Gaps found: {result_summary.get('gaps_found', 0)} | "
                f"Avg GEO score: {result_summary.get('avg_geo_score', 0):.2f}"
            )
            with httpx.Client(timeout=8) as client:
                client.post(
                    f"{GUILD_API_BASE}/sessions/{self._session_id}/events",
                    json={"content": content, "mode": "text"},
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
                    f"{GUILD_API_BASE}/me/sessions",
                    params={"limit": limit},
                    headers=self._headers,
                )
                if resp.status_code < 300:
                    return resp.json().get("items", [])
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
