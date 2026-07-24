# EvolutionLoop — `backend/swarm/loop.py`

## Role
Makes AgentIntel a **self-evolving** swarm. After each run, it scores quality, extracts learnings, and injects them into the next run's context so the swarm improves over time.

## Quality Scoring (0–10)

| Metric | Max points | Formula |
|---|---|---|
| Recommendations | 4.0 pts | `min(count × 0.8, 4.0)` |
| Gaps found | 2.0 pts | `min(count × 0.3, 2.0)` |
| Avg GEO score | 2.0 pts | `min(geo × 0.3, 2.0)` |
| Executive summary | 1.0 pt | if summary > 50 chars |
| Quick wins | 1.0 pt | `min(count × 0.5, 1.0)` |

A typical run scores **2.6–7.8/10** depending on how many recommendations and gaps the LLM produces.

## Learning Extraction
After each run, the loop extracts up to 3 learnings:
1. If quality improved: `"Iteration N: quality improved to X/10 (+Y)"`
2. Most common gap type: `"Most common gap type: missing_tutorial (3 instances)"`
3. Top recommendation title + improvement estimate
4. GEO score guidance: `"GEO score is low (5.4/10) — focus on directness and FAQ coverage"`

These learnings are stored in `data/learnings.json` (up to 20 kept) and injected into the next iteration's PlannerAgent prompt.

## Persistence
`data/learnings.json`:
```json
{
  "learnings": ["Iteration 1: quality improved...", "Most common gap..."],
  "quality_scores": [2.6, 4.2, 5.8],
  "iteration": 3
}
```

## Modes
- **Single run** (`continuous=false`): one iteration triggered by `POST /analyze`, then done.
- **Continuous** (`continuous=true`): loops with `EVOLUTION_INTERVAL_SECONDS` (default 300s) delay between iterations.

## Thread Safety
`run_once()` is an async coroutine. `main.py` wraps it in `_run_once_in_thread()` which creates a fresh `asyncio` event loop in the thread pool worker — necessary because the main FastAPI event loop must stay free to serve SSE clients.

## Key Property
`latest_result` — the most recent complete result dict, returned by `GET /result`.
