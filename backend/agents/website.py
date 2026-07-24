"""Website Agent — scrapes and analyzes target documentation."""
from agents.base import BaseAgent
from tools.scraper import scrape_pages
from tools.vectorstore import get_store
from config import TARGET_URLS


class WebsiteAgent(BaseAgent):
    name = "website_agent"

    SYSTEM = """You are a documentation analyst. You receive raw documentation content and extract:
1. Key concepts covered
2. Tutorial types available
3. FAQ/Q&A coverage
4. Code example quality
5. Architecture diagram mentions
6. Beginner vs advanced content ratio
7. Overall documentation strengths

Respond with valid JSON only:
{
  "source": "OpenAI",
  "concepts": ["list of concepts covered"],
  "tutorials": ["types of tutorials available"],
  "has_faqs": true/false,
  "faq_count": number,
  "code_examples": number,
  "has_architecture_diagrams": true/false,
  "beginner_friendly": true/false,
  "strengths": ["strength1", "strength2"],
  "weaknesses": ["weakness1", "weakness2"],
  "page_count": number,
  "summary": "one paragraph summary"
}"""

    def run(self, context: dict) -> dict:
        focus = context.get("focus", {}).get("website_agent", "general analysis")
        self.emit("start", {"focus": focus, "urls": TARGET_URLS})
        print(f"[website_agent] Scraping {len(TARGET_URLS)} OpenAI doc pages...")

        pages = scrape_pages(TARGET_URLS, delay=0.3)
        store = get_store()
        ok = [p for p in pages if not p["error"]]
        print(f"[website_agent] {len(ok)}/{len(pages)} pages scraped. Indexing...")

        for page in ok:
            store.add(
                text=page["content"][:2000],
                metadata={"source": "OpenAI", "url": page["url"], "title": page["title"]},
            )

        combined = "\n\n---\n\n".join(
            f"URL: {p['url']}\nTitle: {p['title']}\n\n{p['content'][:1500]}"
            for p in ok
        )[:6000]

        print(f"[website_agent] Calling LLM for analysis...")
        raw = self._llm(
            self.SYSTEM,
            f"Focus: {focus}\n\nDocumentation content:\n{combined}",
        )

        try:
            analysis = self._parse_json(raw)
        except Exception:
            analysis = {"source": "OpenAI", "summary": raw[:500], "concepts": [], "strengths": [], "weaknesses": []}

        analysis["pages"] = [
            {"url": p["url"], "title": p["title"], "word_count": p["word_count"], "faqs": p["faqs"]}
            for p in pages
        ]
        print(f"[website_agent] Done. {len(analysis.get('concepts',[]))} concepts found.")
        self.emit("done", {"pages_scraped": len(pages), "concepts": analysis.get("concepts", [])})
        return analysis
