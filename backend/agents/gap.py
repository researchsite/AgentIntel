"""Content Gap Agent — finds what's missing in target vs competitors."""
from agents.base import BaseAgent
from tools.vectorstore import get_store


class GapAgent(BaseAgent):
    name = "gap_agent"

    SYSTEM = """You are a content gap analyst. Compare target documentation against competitors.
Find specific, actionable gaps — not vague suggestions.

Types of gaps:
- missing_tutorial: A how-to guide that competitors have but target doesn't
- missing_faq: A question competitors answer that target ignores
- missing_concept: A concept competitors cover well that target covers poorly
- missing_comparison: A comparison page competitors have that target needs
- missing_example: A code example type that competitors provide but target doesn't
- weak_coverage: A topic target mentions but explains far less thoroughly than competitors

Respond with valid JSON only:
{
  "gaps": [
    {
      "type": "missing_tutorial|missing_faq|missing_concept|missing_comparison|missing_example|weak_coverage",
      "title": "specific gap title",
      "description": "detailed description of what's missing",
      "missing_in": "OpenAI",
      "present_in": "LangChain, CrewAI",
      "evidence": "specific evidence from competitor docs",
      "user_need": "what user question this would answer",
      "priority": "high|medium|low"
    }
  ],
  "gap_count": number,
  "critical_gaps": ["top 3 most important gaps"]
}"""

    def run(self, context: dict) -> dict:
        website_data = context.get("website_data", {})
        competitor_data = context.get("competitor_data", {})
        knowledge_data = context.get("knowledge_data", {})
        focus = context.get("focus", {}).get("gap_agent", "all gaps")

        self.emit("start", {"focus": focus})

        target_summary = f"""Target (OpenAI):
Concepts: {', '.join(website_data.get('concepts', [])[:15])}
Strengths: {', '.join(website_data.get('strengths', [])[:5])}
Weaknesses: {', '.join(website_data.get('weaknesses', [])[:5])}
Has FAQs: {website_data.get('has_faqs', False)}
Code examples: {website_data.get('code_examples', 0)}
"""

        competitor_summary = "\n".join(
            f"""Competitor {name}:
  Concepts: {', '.join(data.get('concepts', [])[:12])}
  Unique strengths: {', '.join(data.get('unique_strengths', [])[:4])}
  FAQ: {data.get('faq_coverage', 'unknown')}
  Tutorials: {data.get('tutorial_depth', 'unknown')}"""
            for name, data in competitor_data.items()
        )

        # Include knowledge graph gaps
        missing_concepts = [
            c["concept"] for c in knowledge_data.get("concepts", [])
            if "OpenAI" in c.get("missing_from", []) or c.get("coverage") == "missing"
        ]
        concept_context = f"\nConcepts missing from OpenAI: {', '.join(missing_concepts[:10])}" if missing_concepts else ""

        raw = self._llm(
            self.SYSTEM,
            f"Focus: {focus}\n\n{target_summary}\n\nCompetitors:\n{competitor_summary}{concept_context}",
        )

        try:
            result = self._parse_json(raw)
        except Exception:
            result = {"gaps": [], "gap_count": 0, "critical_gaps": []}

        self.emit("done", {"gap_count": result.get("gap_count", len(result.get("gaps", [])))})
        return result
