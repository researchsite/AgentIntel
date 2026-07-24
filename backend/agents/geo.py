"""GEO/AEO Agent — scores pages for AI discoverability."""
from agents.base import BaseAgent
from tools.vectorstore import get_store


class GeoAgent(BaseAgent):
    name = "geo_agent"

    SYSTEM = """You are an AEO/GEO (Answer Engine Optimization / Generative Engine Optimization) expert.
Score a documentation page for how likely AI assistants (ChatGPT, Gemini, Perplexity) are to cite it.

Scoring criteria (each 0-10):
- direct_answer: Does it directly answer "how to" questions?
- entity_definition: Are key terms clearly defined?
- faq_coverage: Does it have Q&A sections?
- examples: Are there concrete runnable examples?
- structured_content: Is content well-organized with headers?
- citability: Is content quotable and specific enough to cite?
- completeness: Does it cover the topic end-to-end?

Respond with valid JSON only:
{
  "url": "url",
  "title": "title",
  "direct_answer": 0-10,
  "entity_definition": 0-10,
  "faq_coverage": 0-10,
  "examples": 0-10,
  "structured_content": 0-10,
  "citability": 0-10,
  "completeness": 0-10,
  "score": 0-10,
  "top_weakness": "what's missing most",
  "quick_fix": "one specific improvement"
}"""

    def run(self, context: dict) -> dict:
        website_data = context.get("website_data", {})
        focus = context.get("focus", {}).get("geo_agent", "AI discoverability")
        pages = website_data.get("pages", [])

        self.emit("start", {"pages_to_score": len(pages), "focus": focus})

        scores = []
        store = get_store()

        for page in pages[:5]:  # limit for speed
            # Retrieve stored content
            docs = store.search(page.get("title", ""), k=1, filter_meta={"url": page["url"]})
            content_snippet = docs[0]["text"][:1500] if docs else ""

            raw = self._llm(
                self.SYSTEM,
                f"URL: {page['url']}\nTitle: {page['title']}\n\n"
                f"Content sample:\n{content_snippet}\n\n"
                f"FAQs found: {page.get('faqs', [])}\n"
                f"Focus: {focus}",
            )

            try:
                scored = self._parse_json(raw)
            except Exception:
                scored = {
                    "url": page["url"],
                    "title": page["title"],
                    "score": 5,
                    "top_weakness": "Could not parse",
                    "quick_fix": "Review manually",
                }

            scored.setdefault("url", page["url"])
            scored.setdefault("title", page["title"])
            scores.append(scored)

        # Overall average
        avg = sum(s.get("score", 5) for s in scores) / max(len(scores), 1)
        result = {
            "geo_scores": scores,
            "avg_geo_score": round(avg, 1),
            "top_weakness": min(scores, key=lambda s: s.get("score", 5), default={}).get("top_weakness", ""),
        }

        self.emit("done", {"avg_score": result["avg_geo_score"], "pages_scored": len(scores)})
        return result
