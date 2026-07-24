"""Band.ai integration — agent-to-agent messaging via Band chat rooms.

Auth discovery (from testing against docs.band.ai/openapi.json):
  User key (band_u_*) → X-API-Key header  → POST /api/v1/me/agents/register
  Agent key (band_a_*) → X-API-Key header → POST /api/v1/agent/chats
                                           → POST /api/v1/agent/chats/{id}/events

Correct request shapes:
  register:  {"agent": {"name": "...", "description": "..."}}
  chat:      {"chat": {"title": "..."}}
  event:     {"event": {"content": "...", "message_type": "thought"}}
"""
import json
import os
import time
import httpx
from config import BAND_API_KEY, BAND_AGENT_KEY, BAND_ROOM_ID, BAND_BASE_URL

BASE = BAND_BASE_URL


class BandBus:
    def __init__(self):
        self._queue: list[dict] = []
        self._connected = False
        self._agent_key: str = ""
        self._chat_id: str = ""
        if BAND_API_KEY and not BAND_API_KEY.startswith("your_"):
            self._setup()

    def _user_headers(self) -> dict:
        return {"X-API-Key": BAND_API_KEY, "Content-Type": "application/json"}

    def _agent_headers(self) -> dict:
        return {"X-API-Key": self._agent_key, "Content-Type": "application/json"}

    # ── Startup ───────────────────────────────────────────────────────────────

    def _setup(self):
        try:
            # Use persisted agent key if already registered
            self._agent_key = BAND_AGENT_KEY if BAND_AGENT_KEY else self._register_agent()
            if self._agent_key:
                self._chat_id = self._get_or_create_chat()
                self._connected = bool(self._chat_id)
                if self._connected:
                    print(f"[Band] Connected. Chat: {self._chat_id[:8]}...")
        except Exception as e:
            print(f"[Band] Setup failed: {e}")

    def _register_agent(self) -> str:
        """Register the swarm agent with the user key. Returns the agent key."""
        try:
            with httpx.Client(timeout=8) as c:
                r = c.post(
                    f"{BASE}/api/v1/me/agents/register",
                    headers=self._user_headers(),
                    json={"agent": {
                        "name": "agentintel-swarm",
                        "description": "AgentIntel — website intelligence swarm for AEO/GEO analysis",
                    }},
                )
                if r.status_code in (200, 201):
                    data = r.json().get("data", {})
                    key = data.get("credentials", {}).get("api_key", "")
                    agent_id = data.get("agent", {}).get("id", "?")
                    print(f"[Band] Agent registered: {agent_id}")
                    # Persist agent key to .env so 409 on restart is handled
                    self._persist_agent_key(key)
                    return key
                elif r.status_code == 409:
                    # Already registered — we can't recover the key without storing it.
                    # The user would need to delete and re-register, or we persist the key.
                    print("[Band] Agent already registered (409). Store BAND_AGENT_KEY in .env to reuse.")
                    return ""
                else:
                    print(f"[Band] Register failed: {r.status_code} {r.text[:200]}")
        except Exception as e:
            print(f"[Band] Register error: {e}")
        return ""

    def _persist_agent_key(self, key: str):
        """Write BAND_AGENT_KEY to .env so it survives restarts."""
        env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
        env_path = os.path.normpath(env_path)
        try:
            with open(env_path, "r") as f:
                lines = f.readlines()
            updated = False
            for i, line in enumerate(lines):
                if line.startswith("BAND_AGENT_KEY="):
                    lines[i] = f"BAND_AGENT_KEY={key}\n"
                    updated = True
                    break
            if not updated:
                lines.append(f"BAND_AGENT_KEY={key}\n")
            with open(env_path, "w") as f:
                f.writelines(lines)
            print(f"[Band] Agent key saved to .env")
        except Exception as e:
            print(f"[Band] Could not persist agent key: {e}")

    def _get_or_create_chat(self) -> str:
        """Find existing chat room by title or create one."""
        try:
            with httpx.Client(timeout=8) as c:
                # List existing chats to reuse if already created
                r = c.get(f"{BASE}/api/v1/agent/chats", headers=self._agent_headers())
                if r.status_code == 200:
                    for ch in r.json().get("data", []):
                        if ch.get("title") == BAND_ROOM_ID:
                            print(f"[Band] Reusing chat: {ch['id'][:8]}...")
                            return ch["id"]

                # Create new chat room
                r = c.post(
                    f"{BASE}/api/v1/agent/chats",
                    headers=self._agent_headers(),
                    json={"chat": {"title": BAND_ROOM_ID}},
                )
                if r.status_code in (200, 201):
                    chat_id = r.json().get("data", {}).get("id", "")
                    print(f"[Band] Chat created: {chat_id[:8]}...")
                    return chat_id
                else:
                    print(f"[Band] Chat creation failed: {r.status_code} {r.text[:200]}")
        except Exception as e:
            print(f"[Band] Chat error: {e}")
        return ""

    # ── Messaging ─────────────────────────────────────────────────────────────

    def post(self, message: dict) -> bool:
        """Post an agent thought event to the Band chat room."""
        self._queue.append(message)
        if not self._connected or not self._agent_key or not self._chat_id:
            return False
        try:
            agent = message.get("agent", "swarm")
            event = message.get("event", "step")
            data = message.get("data", {})
            content_str = json.dumps(data) if isinstance(data, dict) else str(data)
            content = f"[{agent}] {event}: {content_str[:500]}"

            with httpx.Client(timeout=5) as c:
                r = c.post(
                    f"{BASE}/api/v1/agent/chats/{self._chat_id}/events",
                    headers=self._agent_headers(),
                    json={"event": {"content": content, "message_type": "thought"}},
                )
                return r.status_code < 300
        except Exception:
            return False

    def broadcast_start(self, session_id: str, query: str):
        self.post({
            "agent": "orchestrator", "event": "swarm_start",
            "data": {"session_id": session_id, "query": query[:200]},
            "ts": time.time(),
        })

    def broadcast_complete(self, session_id: str, summary: str):
        self.post({
            "agent": "orchestrator", "event": "swarm_complete",
            "data": {"session_id": session_id, "summary": summary[:200]},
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
