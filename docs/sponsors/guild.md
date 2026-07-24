# Guild.ai — `backend/sponsors/guild.py`

## What It Is
Guild.ai is an agent monitoring and run-tracking platform. AgentIntel uses it to register each swarm run, log per-agent events, and record quality scores — creating an audit trail of the swarm's evolution over time.

## API Used
REST API at `https://api.guild.ai/v1`:
- `POST /runs` — start a new run
- `POST /runs/{id}/events` — log agent events (status changes)
- `POST /runs/{id}/complete` — mark run complete with quality score

## Auth
Bearer token from CLI auth:
```bash
npm install -g @guildai/cli
guild auth login   # opens browser, saves token
```
The token goes in `.env` as `GUILD_API_KEY`.

## Current Status
`GUILD_API_KEY` is set to placeholder `your_guild_api_key_here` → `is_connected = False`. The swarm logs to `guild_run_id: "local_{session_id}"` as a fallback.

## Connectivity Check
`GuildMonitor._try_connect()` calls `GET /runs` on startup. Sets `is_connected = True` only if `status < 400`. Skips the check if key starts with `"your_"`.

## Run Tracking
Each swarm run creates a Guild run object:
```python
guild.start_run(session_id, query, iteration)
# → for each agent step:
guild.log_agent_event(agent_name, status, {"summary": "..."})
# → at end:
guild.complete_run({
    "recommendations_count": 6,
    "gaps_found": 6,
    "avg_geo_score": 5.4,
}, quality_score=7.8)
```

## To Activate
```bash
npm install -g @guildai/cli
guild auth login
# Copy the token to backend/.env as GUILD_API_KEY
```
