# RecommendationAgent — `backend/agents/recommendation.py`

## Role
Takes gaps and GEO scores and produces a prioritized, business-ready action plan for the documentation team — with impact, effort, expected improvement percentage, and an executive summary.

## Logic

```
gap_data.gaps (up to 12 gaps) + geo_data scores + learnings from evolution loop
  → structured prompt with gap list + GEO weakness analysis + iteration learnings
  → LLM (2048 max_tokens) → ranked recommendations JSON
```

### GEO Integration
The 3 worst-scoring pages (by GEO score) are included in the prompt with their `quick_fix` strings. This means recommendations cover both structural gaps (from GapAgent) and discoverability improvements (from GeoAgent).

### Learnings Injection
The evolution loop's last 5 learnings are injected. Over multiple iterations, if the LLM repeatedly flags "FAQ coverage" as the top weakness, the planner and recommendation agent will weight FAQ-related improvements more heavily.

### Output Fields
| Field | Purpose |
|---|---|
| `rank` | Priority ordering (1 = most impactful) |
| `title` | Specific, actionable title for the doc team |
| `description` | Exactly what to write and why |
| `impact` | `low / medium / high / critical` |
| `effort` | `low / medium / high` (writing effort) |
| `improvement` | Estimated % improvement in AI discoverability |
| `time_estimate` | How long to write |
| `content_type` | `tutorial / faq / guide / comparison / reference / example` |
| `addresses_gap` | Which gap this recommendation fixes |
| `example_structure` | Suggested H1/section outline |

## Output shape
```json
{
  "recommendations": [
    {
      "rank": 1,
      "title": "Create a comprehensive FAQ section on agent failures",
      "description": "Write 8–10 Q&A pairs covering the most common agent errors...",
      "impact": "high",
      "effort": "low",
      "improvement": "+15%",
      "time_estimate": "2 days",
      "content_type": "faq",
      "addresses_gap": "missing_faq: How to troubleshoot agent failures"
    }
  ],
  "total_estimated_improvement": "+62%",
  "quick_wins": ["Add FAQ section (2 days)", "Add comparison chart (1 day)"],
  "executive_summary": "OpenAI's agent documentation is technically accurate but lacks..."
}
```
