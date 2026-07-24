# PlannerAgent — `backend/agents/planner.py`

## Role
First agent in every swarm run. Converts a free-text user query into a structured plan that tells every downstream agent exactly what to focus on. Uses the cheapest/fastest LLM (llama3.2:3b via Ollama, or gpt-4.1-nano via OpenAI) since its output is small JSON.

## Logic

```
User query + last 3 learnings from evolution loop
  → LLM (routing model)
  → JSON plan:
      intent       – one-sentence goal
      agents       – ordered list of agents to invoke
      focus        – per-agent instruction string
      priority     – what matters most to the user
```

### Fallback
If the LLM call fails or returns unparseable JSON, the planner defaults to invoking all 6 downstream agents with a generic focus. This ensures the swarm always completes even when the router is down.

### Learnings Injection
The evolution loop passes its last 3 learnings (e.g. "GEO score was low — focus on FAQ coverage") into the planner's prompt so each iteration builds on the previous one.

## Key Decisions
- Uses `OLLAMA_ROUTING_MODEL` (llama3.2:3b) — lighter than the 7B analysis model.
- With OpenAI, uses the same `OPENAI_ROUTING_MODEL` (gpt-4.1-nano) — fast and cheap.
- Does NOT do any scraping or LLM analysis — just routing.

## Output shape
```json
{
  "intent": "Compare OpenAI and LangChain agent documentation quality",
  "agents": ["website_agent", "competitor_agent", "knowledge_agent", "geo_agent", "gap_agent", "recommendation_agent"],
  "focus": {
    "website_agent": "Focus on agent orchestration patterns and tool use examples",
    "competitor_agent": "Identify unique tutorials and FAQ sections in LangChain docs"
  },
  "priority": "find actionable content gaps"
}
```
