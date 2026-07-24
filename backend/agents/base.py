"""Base agent: wraps Ollama/OpenAI calls and Band messaging."""
import json
import time
import httpx
from config import (
    OLLAMA_BASE_URL, OLLAMA_ANALYSIS_MODEL, OLLAMA_ROUTING_MODEL,
    OPENAI_API_KEY, OPENAI_ANALYSIS_MODEL, USE_OPENAI,
)


class BaseAgent:
    name: str = "base"
    model: str = OLLAMA_ANALYSIS_MODEL

    def __init__(self, band_bus=None):
        self.band_bus = band_bus  # injected Band message bus
        self._log: list[dict] = []

    def _llm(self, system: str, user: str, model: str | None = None) -> str:
        """Call OpenAI or Ollama depending on OPENAI_API_KEY. Returns empty string on error."""
        if USE_OPENAI:
            return self._llm_openai(system, user, model)
        return self._llm_ollama(system, user, model)

    def _llm_openai(self, system: str, user: str, model: str | None = None) -> str:
        m = model or OPENAI_ANALYSIS_MODEL
        try:
            with httpx.Client(timeout=60) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": m,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "temperature": 0.2,
                        "max_tokens": 2048,
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"[{self.name}] OpenAI error ({m}): {e}")
            return ""

    def _llm_ollama(self, system: str, user: str, model: str | None = None) -> str:
        m = model or self.model
        try:
            with httpx.Client(timeout=180) as client:
                resp = client.post(
                    f"{OLLAMA_BASE_URL}/api/chat",
                    json={
                        "model": m,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                        "stream": False,
                        "options": {"temperature": 0.2, "num_predict": 512},
                    },
                )
                resp.raise_for_status()
                return resp.json()["message"]["content"].strip()
        except Exception as e:
            print(f"[{self.name}] Ollama error ({m}): {e}")
            return ""

    def _parse_json(self, raw: str) -> dict | list:
        """Extract JSON from LLM output (which may contain markdown fences or trailing text)."""
        import re
        original = raw
        # Strip markdown code fences first
        match = re.search(r"```(?:json)?\s*([\s\S]+?)```", raw)
        if match:
            raw = match.group(1)
        raw = raw.strip()
        # Fast path: valid JSON as-is
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        # Find first { or [ and use raw_decode (handles trailing text)
        start = len(raw)
        for ch in ("{", "["):
            idx = raw.find(ch)
            if idx != -1 and idx < start:
                start = idx
        if start < len(raw):
            try:
                obj, _ = json.JSONDecoder().raw_decode(raw, start)
                return obj
            except json.JSONDecodeError as e:
                print(f"[{self.name}] JSON parse failed: {e} | preview: {original[:200]}")
        return {}

    def emit(self, event: str, data: dict):
        """Post a message to Band bus (if connected) and local log."""
        msg = {"agent": self.name, "event": event, "data": data, "ts": time.time()}
        self._log.append(msg)
        if self.band_bus:
            self.band_bus.post(msg)

    def run(self, context: dict) -> dict:
        raise NotImplementedError
