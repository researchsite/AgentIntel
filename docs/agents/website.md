# WebsiteAgent — `backend/agents/website.py`

## Role
Scrapes OpenAI's agent documentation (5 pages) and extracts structured intelligence: concepts covered, tutorial types, FAQ presence, code example count, strengths, and weaknesses.

## Logic

```
TARGET_URLS (5 OpenAI doc pages)
  → scrape_pages() [with 24h disk cache]
  → filter pages without errors
  → add each page's text to VectorStore (for GeoAgent to query later)
  → build combined text (up to 6000 chars) from all pages
  → LLM analysis → structured JSON
  → attach raw page metadata (url, title, word_count, faqs)
```

### Scraping
Uses `tools/scraper.py` which:
- Fetches HTML, strips scripts/style, extracts `<p>` and `<h*>` text
- Detects FAQ-like content (questions ending with `?`)
- Caches result on disk for 24h — no HTTP requests on re-runs

### VectorStore Writes
Each page's first 2000 chars is added to the shared VectorStore. This is what `GeoAgent` later retrieves via `store.search()` to score individual pages.

### Runs in parallel with CompetitorAgent
`SwarmOrchestrator` submits `_run_website` and `_run_competitor` to a 2-thread pool simultaneously, cutting total scrape+LLM time roughly in half.

## Output shape
```json
{
  "source": "OpenAI",
  "concepts": ["Agent", "Tool Calling", "MCP", "Memory", ...],
  "tutorials": ["quickstart", "async patterns"],
  "has_faqs": false,
  "faq_count": 0,
  "code_examples": 8,
  "has_architecture_diagrams": false,
  "beginner_friendly": true,
  "strengths": ["Comprehensive API reference", "Runnable code examples"],
  "weaknesses": ["No FAQ section", "Missing multi-agent tutorial"],
  "page_count": 5,
  "summary": "...",
  "pages": [{ "url": "...", "title": "...", "word_count": 1200, "faqs": [] }, ...]
}
```
