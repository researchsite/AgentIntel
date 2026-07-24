# Actian VectorAI DB — `backend/sponsors/actian.py`

## What It Is
Actian VectorAI DB is a Qdrant-compatible vector database distributed as a Windows service (and Docker image). It exposes the full Qdrant REST API on port 6573.

**No SQL, no ODBC, no username/password for local installs.** Just HTTP.

## Windows Services
- `ActianVectorAIDB` — main DB process (port 6573)
- `ActianVectorAIDBDashboard` — web UI (port 6575)

Start them with:
```powershell
Start-Service ActianVectorAIDB, ActianVectorAIDBDashboard
```

## Collection Setup
Collection `agentintel` is created automatically on first connect:
```http
PUT /collections/agentintel
{ "vectors": { "size": 48, "distance": "Cosine" } }
```
Vector dimension must match the local VectorStore (48 words in vocabulary).

## What Gets Stored
| Type | When stored | Key fields |
|---|---|---|
| Page chunk | After WebsiteAgent or CompetitorAgent scrapes | source, url, title, content, chunk_type |
| Swarm result | After EvolutionLoop scores the run | quality_score, recs_count, gaps_found, avg_geo |

## Key Methods
- `store_chunk()` — index a doc page with embedding + metadata
- `store_result()` — save a swarm run summary with quality score
- `search(query, k)` — semantic search across all stored chunks
- `get_recent_results(limit)` — scroll most recent swarm results (ordered by created_at)

## Health Integration
`GET /health` includes `actian_connected: true/false`. If Actian is down, the swarm continues without it — all sponsor writes are wrapped in try/except and fail silently.

## Port Discovery
The port mapping `6573 → 6333` (Qdrant's default port) was discovered by reading the Actian Docker compose scripts. This is why the local install uses 6573 rather than the Qdrant-standard 6333.
