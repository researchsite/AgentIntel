# Scraper — `backend/tools/scraper.py`

## Role
HTTP scraping tool with 24-hour disk cache. Used by WebsiteAgent and CompetitorAgent to fetch documentation pages. After the first fetch, subsequent runs skip all HTTP requests entirely.

## Cache Design

```
URL → MD5 hex → ./data/scrape_cache/{hash}.json
{
  "url": "...",
  "cached_at": 1784923604.1,
  "title": "...",
  "content": "...",
  "word_count": 1200,
  "faqs": [...]
}
```

TTL = 86400 seconds (24 hours). If the cache file exists and `cached_at` is within 24h, the file is returned immediately — no HTTP request, no polite delay.

## scrape_pages() — main function

```python
def scrape_pages(urls: list[str], delay: float = 0.3) -> list[dict]:
```

For each URL:
1. Check disk cache → return if fresh
2. Fetch with httpx (timeout 30s, follow redirects)
3. Parse with BeautifulSoup — extract `<p>`, `<h1>`–`<h4>`, `<li>` text
4. Detect FAQs: paragraphs or headings that end with `?`
5. Save to disk cache
6. Sleep `delay` seconds (only for live requests, skipped for cache hits)

## Error Handling
Returns `{"error": "...", "content": "", ...}` for any failure. Callers filter with `[p for p in pages if not p["error"]]`.

## Page Dict Shape
```python
{
  "url": "https://...",
  "title": "Agents SDK | OpenAI API",
  "content": "full extracted text...",
  "word_count": 1547,
  "faqs": ["What is an agent?", "How do I handle errors?"],
  "error": None,    # or error message string
}
```

## Demo Impact
- First run: ~9 HTTP requests × 1–3s each = 9–27s of scraping
- Re-runs: 0 HTTP requests, scraping done in <0.1s
- This is why the swarm completes in 41s on re-runs (was potentially minutes on first run)
