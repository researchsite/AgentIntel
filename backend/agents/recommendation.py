"""Recommendation Agent — ranks content improvements by business impact."""
from agents.base import BaseAgent


class RecommendationAgent(BaseAgent):
    name = "recommendation_agent"

    SYSTEM = """You are a strategic content advisor for AI documentation teams.
Given content gaps and GEO scores, produce concrete, prioritized recommendations.

For each recommendation, estimate:
- impact: low/medium/high/critical
- effort: low/medium/high (writing effort)
- improvement: estimated % improvement in AI discoverability
- time_estimate: "1 day / 1 week / 2 weeks"

Respond with valid JSON only:
{
  "recommendations": [
    {
      "rank": 1,
      "title": "specific actionable title",
      "description": "exactly what to write and why",
      "impact": "high",
      "effort": "medium",
      "improvement": "+12%",
      "time_estimate": "3 days",
      "content_type": "tutorial|faq|guide|comparison|reference|example",
      "addresses_gap": "which gap this fixes",
      "example_structure": "H1: ... / Section 1: ... / Section 2: ..."
    }
  ],
  "total_estimated_improvement": "+X%",
  "quick_wins": ["top 2 low-effort high-impact actions"],
  "executive_summary": "2-3 sentence summary for leadership"
}"""

    def run(self, context: dict) -> dict:
        gaps = context.get("gap_data", {}).get("gaps", [])
        geo_result = context.get("geo_data", {})
        website_data = context.get("website_data", {})
        learnings = context.get("learnings", [])
        focus = context.get("focus", {}).get("recommendation_agent", "highest impact first")

        self.emit("start", {"gaps_to_prioritize": len(gaps), "focus": focus})

        # Format inputs
        gaps_text = "\n".join(
            f"- [{g.get('priority', 'medium').upper()}] {g.get('type', 'gap')}: {g.get('title', '')} "
            f"(present in: {g.get('present_in', 'competitors')})"
            for g in gaps[:12]
        )

        geo_text = f"Average GEO score: {geo_result.get('avg_geo_score', '?')}/10\n"
        geo_text += f"Top weakness: {geo_result.get('top_weakness', '')}\n"
        worst_pages = sorted(
            geo_result.get("geo_scores", []),
            key=lambda x: x.get("score", 10),
        )[:3]
        for p in worst_pages:
            geo_text += f"- {p.get('title', '')} (score: {p.get('score', '?')}): {p.get('quick_fix', '')}\n"

        learning_ctx = ""
        if learnings:
            learning_ctx = "\n\nPrevious iteration learnings to apply:\n" + "\n".join(
                f"- {l}" for l in learnings[-5:]
            )

        raw = self._llm(
            self.SYSTEM,
            f"Target: OpenAI Agents documentation\nFocus: {focus}\n\n"
            f"Content Gaps:\n{gaps_text}\n\n"
            f"GEO Analysis:\n{geo_text}"
            f"{learning_ctx}",
        )

        try:
            result = self._parse_json(raw)
        except Exception:
            result = {
                "recommendations": [],
                "total_estimated_improvement": "unknown",
                "quick_wins": [],
                "executive_summary": raw[:400],
            }

        self.emit("done", {
            "count": len(result.get("recommendations", [])),
            "estimated_improvement": result.get("total_estimated_improvement", "?"),
        })
        return result
