# GeoAgent — `backend/agents/geo.py`

## Role
Scores each OpenAI documentation page for AI discoverability — how likely ChatGPT, Gemini, Perplexity, and other LLMs are to cite or recommend that page in response to a user query. This is called **AEO (Answer Engine Optimization)** or **GEO (Generative Engine Optimization)**.

## Scoring Criteria (each 0–10)
| Criterion | What it measures |
|---|---|
| `direct_answer` | Does the page directly answer "how to" questions? |
| `entity_definition` | Are key terms (agent, tool, handoff) clearly defined? |
| `faq_coverage` | Does it have Q&A / FAQ sections? |
| `examples` | Are there concrete, runnable code examples? |
| `structured_content` | Is content organized with headers, tables, bullet lists? |
| `citability` | Is content quotable and specific enough for an LLM to cite? |
| `completeness` | Does the page cover the topic end-to-end without gaps? |

## Logic

```
website_data.pages (up to 5)
  → for each page:
      store.search(title, filter by URL) → content snippet from VectorStore
      LLM prompt with content + FAQ list + focus
      → JSON with 7 criteria scores + overall score + top_weakness + quick_fix
  → average all scores → avg_geo_score
```

### VectorStore Retrieval
Instead of re-scraping, `GeoAgent` retrieves each page's stored text from the VectorStore using a metadata filter on the URL. This ensures consistent content between the WebsiteAgent's analysis and the GEO scoring.

## Key Finding
OpenAI docs average **5.4/10** — strongest on structured_content and citability, weakest on faq_coverage (0–2) and direct_answer (3–5).

## Output shape
```json
{
  "geo_scores": [
    {
      "url": "https://platform.openai.com/docs/guides/agents",
      "title": "Agents SDK | OpenAI API",
      "direct_answer": 4,
      "entity_definition": 6,
      "faq_coverage": 0,
      "examples": 3,
      "structured_content": 7,
      "citability": 5,
      "completeness": 6,
      "score": 5,
      "top_weakness": "No FAQ section, no explicit term definitions",
      "quick_fix": "Add a FAQ section with 5–8 common questions"
    }
  ],
  "avg_geo_score": 5.4,
  "top_weakness": "..."
}
```
