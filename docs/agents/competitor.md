# CompetitorAgent — `backend/agents/competitor.py`

## Role
Scrapes competitor documentation (LangChain and CrewAI) and produces a structured comparison per competitor: concepts, unique strengths, FAQ coverage, tutorial depth, and a brief summary.

## Logic

```
COMPETITOR_URLS dict (LangChain: 2 pages, CrewAI: 4 pages)
  → per-competitor:
      scrape_pages() → add to VectorStore
      LLM analysis → competitor profile JSON
  → return dict keyed by competitor name
```

### Prompt
The LLM is asked to return a JSON object per competitor covering:
- `concepts` – list of AI concepts covered
- `unique_strengths` – what this framework does better than OpenAI's docs
- `faq_coverage` – "none" / "partial" / "comprehensive"
- `tutorial_depth` – "shallow" / "moderate" / "deep"
- `summary` – one paragraph

### Runs in parallel with WebsiteAgent
Submitted to the same `ThreadPoolExecutor(max_workers=2)` in `SwarmOrchestrator`, so LangChain+CrewAI scraping and analysis happen simultaneously with OpenAI scraping.

## Key Data Consumers
- `KnowledgeAgent` uses `competitor_data[name].get("concepts")` to compare concept coverage
- `GapAgent` uses `unique_strengths`, `faq_coverage`, `tutorial_depth` as evidence for gaps

## Output shape
```json
{
  "LangChain": {
    "concepts": ["Chain", "Agent", "Memory", "Tool", "MCP"],
    "unique_strengths": ["Deep tutorials", "LangSmith integration"],
    "faq_coverage": "partial",
    "tutorial_depth": "deep",
    "summary": "LangChain has the most comprehensive tutorial coverage..."
  },
  "CrewAI": {
    "concepts": ["Crew", "Agent", "Task", "Flow", "Memory"],
    "unique_strengths": ["Role-based agents", "Flow state machine"],
    "faq_coverage": "none",
    "tutorial_depth": "moderate",
    "summary": "CrewAI shines in multi-agent collaboration patterns..."
  }
}
```
