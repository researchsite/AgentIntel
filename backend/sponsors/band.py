"""Band.ai integration — agent-to-agent messaging via Band chat rooms.

Band uses a two-tier key system:
  User key (band_u_*)  -> POST /api/v1/me/agents/register  (get agent key)
  Agent key (band_a_*) -> POST /api/v1/agent/chats/{id}/events  (post events)

Startup sequence:
  1. Use user key to register (or retrieve) the swarm agent
  2. Create/reuse a chat room for this swarm session
  3. Post tool_call / thought events as the swarm runs
"""
import json
import time
import httpx
from config import BAND_API_KEY, BAND_ROOM_ID, BAND_BASE_URL

BASE = BAND_BASE_URL  # https://app.band.ai


class BandBus:
    def __init__(self):
        self._queue: list[dict] = []
        self._connected = False
        self._agent_key: str = ""
        self._chat_id: str = ""
        self._user_headers = {
            "Authorization": f"Bearer {BAND_API_KEY}",
            "Content-Type": "application/json",
        }
        if BAND_API_KEY and not BAND_API_KEY.startswith("your_"):
            self._setup()

    # ── Startup ───────────────────────────────────────────────────────────────

    def _setup(self):
        """Register agent with user key, then create/find a chat room."""
        try:
            self._agent_key = self._get_or_register_agent()
            if self._agent_key:
                self._chat_id = self._get_or_create_chat()
                self._connected = bool(self._chat_id)
                if self._connected:
                    print(f"[Band] Connected. Chat room: {self._chat_id}")
        except Exception as e:
            print(f"[Band] Setup failed: {e}")

    def _get_or_register_agent(self) -> str:
        """Return existing agent key or register a new one."""
        # Check if we already own an agent named agentintel-swarm
        try:
            with httpx.Client(timeout=8) as c:
                r = c.get(f"{BASE}/api/v1/me/agents", headers=self._user_headers,
                          params={"name": "agentintel-swarm"})
                if r.status_code == 200:
                    agents = r.json().get("data", [])
                    for a in agents:
                        if a.get("name") == "agentintel-swarm" and a.get("is_external"):
                            # We can't recover the key once issued; register fresh if needed
                            pass
        except Exception:
            pass

        # Register a new external agent
        try:
            with httpx.Client(timeout=8) as c:
                r = c.post(
                    f"{BASE}/api/v1/me/agents/register",
                    headers=self._user_headers,
                    json={
                        "name": "agentintel-swarm",
                        "description": "AgentIntel swarm — website intelligence and AEO/GEO analysis",
                    },
                )
                if r.status_code in (200, 201):
                    data = r.json().get("data", r.json())
                    key = data.get("api_key", "")
                    print(f"[Band] Agent registered: {data.get('id', '?')}")
                    return key
                elif r.status_code == 409:
                    print("[Band] Agent already registered — cannot recover key. Using events only.")
                    return ""
                else:
                    print(f"[Band] Register failed: {r.status_code} {r.text[:200]}")
        except Exception as e:
            print(f"[Band] Register error: {e}")
        return ""

    def _get_or_create_chat(self) -> str:
        """Create a chat room for this swarm session."""
        agent_headers = {
            "Authorization": f"Bearer {self._agent_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=8) as c:
                # List existing chats first
                r = c.get(f"{BASE}/api/v1/agent/chats", headers=agent_headers)
                if r.status_code == 200:
                    chats = r.json().get("data", [])
                    for ch in chats:
                        if ch.get("title") == BAND_ROOM_ID:
                            return ch["id"]

                # Create a new chat room
                r = c.post(
                    f"{BASE}/api/v1/agent/chats",
                    headers=agent_headers,
                    json={"title": BAND_ROOM_ID},
                )
                if r.status_code in (200, 201):
                    chat_id = r.json().get("data", {}).get("id", "")
                    print(f"[Band] Chat room created: {chat_id}")
                    return chat_id
        except Exception as e:
            print(f"[Band] Chat setup error: {e}")
        return ""

    # ── Messaging ─────────────────────────────────────────────────────────────

    def post(self, message: dict) -> bool:
        """Post an agent event to the Band chat room."""
        self._queue.append(message)
        if not self._connected or not self._agent_key or not self._chat_id:
            return False
        try:
            agent_headers = {
                "Authorization": f"Bearer {self._agent_key}",
                "Content-Type": "application/json",
            }
            event_type = message.get("event", "thought")
            content = message.get("data", {})
            if isinstance(content, dict):
                content = json.dumps(content)

            with httpx.Client(timeout=5) as c:
                r = c.post(
                    f"{BASE}/api/v1/agent/chats/{self._chat_id}/events",
                    headers=agent_headers,
                    json={
                        "event": {
                            "type": "thought",
                            "content": f"[{message.get('agent','swarm')}] {event_type}: {content[:500]}",
                        }
                    },
                )
                return r.status_code < 300
        except Exception:
            return False

    def get_messages(self, since_ts: float | None = None) -> list[dict]:
        return self._queue

    def broadcast_start(self, session_id: str, query: str):
        self.post({
            "agent": "orchestrator",
            "event": "swarm_start",
            "data": {"session_id": session_id, "query": query},
            "ts": time.time(),
        })

    def broadcast_complete(self, session_id: str, summary: str):
        self.post({
            "agent": "orchestrator",
            "event": "swarm_complete",
            "data": {"session_id": session_id, "summary": summary},
            "ts": time.time(),
        })

    @property
    def message_log(self) -> list[dict]:
        return self._queue

    @property
    def is_connected(self) -> bool:
        return self._connected


_bus: BandBus | None = None


def get_bus() -> BandBus:
    global _bus
    if _bus is None:
        _bus = BandBus()
    return _bus
