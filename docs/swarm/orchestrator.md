# SwarmOrchestrator — `backend/swarm/orchestrator.py`

## Role
Coordinates all 7 agents in the correct sequence, handles parallel execution for speed, assembles the final result dict, persists to Actian and cited.md, and reports every step back via SSE callback.

## Execution Sequence

```
1. PlannerAgent          [~2s]    routes query, sets focus
2. WebsiteAgent   ──┐   [~5s]    parallel: scrape OpenAI (cached)
3. CompetitorAgent──┘   [~9s]    parallel: scrape LangChain+CrewAI (cached)
4. KnowledgeAgent        [~8s]    builds NetworkX concept graph
5. GeoAgent              [~7s]    scores 5 pages for AEO/GEO
6. GapAgent              [~5s]    finds 6 content gaps
7. RecommendationAgent   [~5s]    ranks 6 recs with +62% impact
Total: ~41 seconds (OpenAI gpt-4.1-nano)
```

## Parallel Execution
Agents 2 and 3 (website + competitor) are submitted to a `ThreadPoolExecutor(max_workers=2)` simultaneously:
```python
with ThreadPoolExecutor(max_workers=2) as pool:
    fut_website    = pool.submit(_run_website)
    fut_competitor = pool.submit(_run_competitor)
    website_data    = fut_website.result()
    competitor_data = fut_competitor.result()
```
This saves ~7 seconds vs sequential execution.

## SSE Step Callback
Every `agent_step(name, status, summary)` call fires the `on_step` callback (provided by `main.py`), which calls `_broadcast()` to push the event via SSE to all connected browser clients in real-time.

## Actian Persistence
After each agent completes, the orchestrator stores chunks in Actian:
- Each OpenAI page → `store_chunk(chunk_id, source="OpenAI", ...)`
- Each competitor summary → `store_chunk(source=competitor_name, ...)`
- After EvolutionLoop scores the result → `store_result(..., quality_score)`

## Result Assembly
The final dict includes:
- `trace` — full step log with timestamps
- `plan` — planner output
- `knowledge_graph` — nodes, edges, counts
- `geo_scores` — per-page scores
- `concepts`, `gaps`, `critical_gaps`
- `recommendations`, `quick_wins`, `executive_summary`
- `evolution` — quality score, delta, history (added by EvolutionLoop after return)
- Sponsor metadata: `band_messages`, `guild_run_id`, `actian_connected`
