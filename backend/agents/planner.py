"""Planner Agent — routes the query to appropriate sub-agents using llama3.2:3b."""
from agents.base import BaseAgent
from config import OLLAMA_ROUTING_MODEL


class PlannerAgent(BaseAgent):
    name = "planner"
    model = OLLAMA_ROUTING_MODEL

    SYSTEM = """You are the Planner for a Website Intelligence Swarm.
Your job: given a user query, decide which agents to invoke and what each should focus on.
Always respond with valid JSON only. No markdown, no explanation outside JSON.

Available agents:
- website_agent: analyzes the target documentation site
- competitor_agent: analyzes competitor docs (LangChain, CrewAI)
- knowledge_agent: builds a concept knowledge graph
- geo_agent: scores pages for AI discoverability (GEO/AEO)
- gap_agent: finds missing content compared to competitors
- recommendation_agent: produces prioritized content recommendations

Return:
{
  "intent": "<one sentence summary of what the user wants>",
  "agents": ["agent1", "agent2", ...],
  "focus": {
    "website_agent": "<specific focus>",
    "competitor_agent": "<specific focus>",
    "knowledge_agent": "<specific focus>",
    "geo_agent": "<specific focus>",
    "gap_agent": "<specific focus>",
    "recommendation_agent": "<specific focus>"
  },
  "priority": "<what matters most to the user>"
}"""

    def run(self, context: dict) -> dict:
        query = context.get("query", "")
        learnings = context.get("learnings", [])

        learning_ctx = ""
        if learnings:
            learning_ctx = f"\n\nPrevious iteration learnings:\n" + "\n".join(
                f"- {l}" for l in learnings[-3:]
            )

        self.emit("start", {"query": query})
        raw = self._llm(
            self.SYSTEM,
            f"User query: {query}{learning_ctx}",
        )
        try:
            plan = self._parse_json(raw)
        except Exception:
            plan = {
                "intent": query,
                "agents": ["website_agent", "competitor_agent", "geo_agent", "gap_agent", "recommendation_agent"],
                "focus": {},
                "priority": "comprehensive analysis",
            }

        self.emit("done", {"plan": plan})
        return plan
