# Band.ai — `backend/sponsors/band.py`

## What It Is
Band.ai provides agent-to-agent communication infrastructure. AgentIntel uses it to broadcast agent events (thoughts, completions) to a shared "jam room" — giving visibility into swarm activity from outside the application.

## Two-Tier Key System
Band has separate keys for user-level and agent-level operations:
- **User key** (`band_u_*`) — for `POST /api/v1/me/agents/register` to register an agent and receive an agent key
- **Agent key** — for `POST /api/v1/agent/chats` and `POST /api/v1/agent/chats/{id}/events`

## API Endpoints Used
Discovered from `https://docs.band.ai/openapi.json`:
```
POST /api/v1/me/agents/register   → register AgentIntel, get agent key
POST /api/v1/agent/chats          → create or retrieve a chat room
POST /api/v1/agent/chats/{id}/events  → post agent thought events
```

## Current Status
The `band_u_*` user key returns `401 {"error": "Invalid JWT token"}` from the register endpoint. Band may require a browser OAuth JWT rather than the raw API key for this endpoint.

**Workaround**: Band messaging falls back gracefully — events are logged locally in `band.message_log` and visible at `GET /band/messages`. The swarm completes normally regardless.

## Connectivity Check
On startup, `BandBus._try_connect()` attempts the register endpoint and sets `is_connected = True` only if it gets a non-401 response. This prevents the `/health` endpoint from falsely reporting "connected" with a placeholder key.

## Message Log
All `post()` calls (whether Band is connected or not) append to `self.message_log`. A typical swarm run sends ~15 events:
- `broadcast_start` — session ID + query
- One event per agent step (7 agents × 2 steps = 14 events)
- `broadcast_complete` — executive summary excerpt

## To Fix
Get a valid JWT bearer token from Band's OAuth flow (browser login at `https://app.band.ai`) and use that as the `BAND_API_KEY`.
