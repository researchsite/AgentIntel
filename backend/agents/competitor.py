"""Competitor Agent — analyzes LangChain and CrewAI documentation."""
from agents.base import BaseAgent
from tools.scraper import scrape_pages
from tools.vectorstore import get_store
from config import COMPETITOR_URLS


class CompetitorAgent(BaseAgent):
    name = "competitor_agent"

    SYSTEM = """You are a competitive intelligence analyst. You receive competitor documentation and extract:
1. Key concepts and topics covered
2. Unique features or approaches the competitor explains well
3. Documentation structure and depth
4. Beginner onboarding quality
5. Comparison vs OpenAI documentation

Respond with valid JSON only:
{
  "competitor": "name",
  "concepts": ["concept1", "concept2"],
  "unique_strengths": ["what this competitor does uniquely well in docs"],
  "beginner_friendly": true/false,
  "has_comparison_guides": true/false,
  "tutorial_depth": "shallow/medium/deep",
  "faq_coverage": "none/minimal/good/comprehensive",
  "code_example_quality": "poor/fair/good/excellent",
  "summary": "one paragraph"
}"""

    def run(self, context: dict) -> dict:
        focus = context.get("focus", {}).get("competitor_agent", "general comparison")
        self.emit("start", {"focus": focus, "competitors": list(COMPETITOR_URLS.keys())})
        print(f"[competitor_agent] Analyzing {list(COMPETITOR_URLS.keys())}...")

        results = {}
        store = get_store()

        for competitor_name, urls in COMPETITOR_URLS.items():
            print(f"[competitor_agent] Scraping {competitor_name} ({len(urls)} pages)...")
            pages = scrape_pages(urls, delay=0.3)

            # Index competitor pages
            for page in pages:
                if page["content"] and not page["error"]:
                    store.add(
                        text=page["content"][:2000],
                        metadata={"source": competitor_name, "url": page["url"], "title": page["title"]},
                    )

            combined = "\n\n---\n\n".join(
                f"URL: {p['url']}\nTitle: {p['title']}\n\n{p['content'][:1500]}"
                for p in pages if not p["error"]
            )[:5000]

            print(f"[competitor_agent] Calling LLM for {competitor_name}...")
            raw = self._llm(
                self.SYSTEM,
                f"Competitor: {competitor_name}\nFocus: {focus}\n\nContent:\n{combined}",
            )

            try:
                analysis = self._parse_json(raw)
            except Exception:
                analysis = {"competitor": competitor_name, "summary": raw[:400], "concepts": [], "unique_strengths": []}

            analysis["pages_scraped"] = len([p for p in pages if not p["error"]])
            results[competitor_name] = analysis

        self.emit("done", {"competitors_analyzed": list(results.keys())})
        return results
