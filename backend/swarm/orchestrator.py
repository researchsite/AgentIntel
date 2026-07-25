"""Swarm Orchestrator — coordinates all agents for one full analysis run."""
import uuid
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Optional

from agents.planner import PlannerAgent
from agents.website import WebsiteAgent
from agents.competitor import CompetitorAgent
from agents.knowledge import KnowledgeAgent
from agents.geo import GeoAgent
from agents.gap import GapAgent
from agents.recommendation import RecommendationAgent
from sponsors.band import get_bus
from sponsors.guild import get_monitor
from sponsors.actian import get_actian
from tools.publisher import publish
from config import OLLAMA_ANALYSIS_MODEL, OPENAI_ANALYSIS_MODEL, USE_OPENAI


class SwarmOrchestrator:
    def __init__(self, on_step: Optional[Callable] = None):
        self.on_step = on_step  # SSE callback for UI

    def _step(self, agent: str, status: str, summary: str = "", data: dict | None = None):
        entry = {"agent": agent, "status": status, "summary": summary, "ts": time.time()}
        if self.on_step:
            self.on_step(entry)
        return entry

    def run(self, query: str, learnings: list[str], iteration: int) -> dict:
        session_id = str(uuid.uuid4())[:8]
        trace: list[dict] = []
        band = get_bus()
        guild = get_monitor()
        actian = get_actian()

        band.broadcast_start(session_id, query)
        guild_run_id = guild.start_run(session_id, query, iteration)

        def agent_step(name, status, summary=""):
            entry = self._step(name, status, summary)
            trace.append(entry)
            guild.log_agent_event(name, status, {"summary": summary})
            return entry

        # ── 1. Planner ─────────────────────────────────────────────────────
        agent_step("planner", "running", "Routing query to agents")
        planner = PlannerAgent(band_bus=band)
        plan = planner.run({"query": query, "learnings": learnings})
        agent_step("planner", "done", plan.get("intent", "Plan ready"))

        context = {"query": query, "plan": plan, "learnings": learnings, "focus": plan.get("focus", {})}

        # ── 2+3. Website + Competitor in parallel ──────────────────────────
        agent_step("website_agent", "running", "Scraping OpenAI docs")
        agent_step("competitor_agent", "running", "Scraping LangChain + CrewAI docs")

        def _run_website():
            a = WebsiteAgent(band_bus=band)
            return a.run(context)

        def _run_competitor():
            a = CompetitorAgent(band_bus=band)
            return a.run(context)

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_website = pool.submit(_run_website)
            fut_competitor = pool.submit(_run_competitor)
            website_data = fut_website.result()
            competitor_data = fut_competitor.result()

        agent_step("website_agent", "done", f"Scraped {len(website_data.get('pages', []))} pages · {len(website_data.get('concepts', []))} concepts")

        # Persist to Actian
        for page in website_data.get("pages", []):
            actian.store_chunk(
                chunk_id=f"openai_{session_id}_{page['url'][-20:]}",
                source="OpenAI", url=page["url"], title=page["title"],
                content=page.get("title", ""), chunk_type="page",
            )

        agent_step("competitor_agent", "done", f"Analyzed {len(competitor_data)} competitors")

        for comp_name, comp_data in competitor_data.items():
            actian.store_chunk(
                chunk_id=f"{comp_name}_{session_id}",
                source=comp_name, url="", title=f"{comp_name} docs",
                content=comp_data.get("summary", ""), chunk_type="competitor_summary",
            )

        # ── 4. Knowledge Graph ─────────────────────────────────────────────
        agent_step("knowledge_agent", "running", "Building concept knowledge graph")
        knowledge_agent = KnowledgeAgent(band_bus=band)
        knowledge_data = knowledge_agent.run({
            **context,
            "website_data": website_data,
            "competitor_data": competitor_data,
        })
        agent_step("knowledge_agent", "done", f"{knowledge_data.get('node_count', 0)} nodes, {knowledge_data.get('edge_count', 0)} edges")

        # ── 5. GEO/AEO Agent ──────────────────────────────────────────────
        agent_step("geo_agent", "running", "Scoring pages for AI discoverability")
        geo_agent = GeoAgent(band_bus=band)
        geo_data = geo_agent.run({**context, "website_data": website_data})
        agent_step("geo_agent", "done", f"Avg GEO score: {geo_data.get('avg_geo_score', '?')}/10")

        # ── 6. Gap Agent ───────────────────────────────────────────────────
        agent_step("gap_agent", "running", "Identifying content gaps")
        gap_agent = GapAgent(band_bus=band)
        gap_data = gap_agent.run({
            **context,
            "website_data": website_data,
            "competitor_data": competitor_data,
            "knowledge_data": knowledge_data,
        })
        agent_step("gap_agent", "done", f"{gap_data.get('gap_count', len(gap_data.get('gaps', [])))} gaps found")

        # ── 7. Recommendation Agent ────────────────────────────────────────
        agent_step("recommendation_agent", "running", "Ranking recommendations by impact")
        rec_agent = RecommendationAgent(band_bus=band)
        rec_data = rec_agent.run({
            **context,
            "website_data": website_data,
            "geo_data": geo_data,
            "gap_data": gap_data,
        })
        recs = rec_data.get("recommendations", [])
        agent_step("recommendation_agent", "done", f"{len(recs)} recommendations · {rec_data.get('total_estimated_improvement', '?')}")

        # ── Assemble result ────────────────────────────────────────────────
        result = {
            "session_id": session_id,
            "query": query,
            "iteration": iteration,
            "model_used": OPENAI_ANALYSIS_MODEL if USE_OPENAI else OLLAMA_ANALYSIS_MODEL,
            "trace": trace,
            "plan": plan,
            "website_analysis": website_data,
            "competitor_analysis": competitor_data,
            "knowledge_graph": knowledge_data,
            "geo_scores": geo_data.get("geo_scores", []),
            "avg_geo_score": geo_data.get("avg_geo_score", 0),
            "concepts": knowledge_data.get("concepts", []),
            "gaps": gap_data.get("gaps", []),
            "critical_gaps": gap_data.get("critical_gaps", []),
            "recommendations": recs,
            "quick_wins": rec_data.get("quick_wins", []),
            "executive_summary": rec_data.get("executive_summary", ""),
            "total_estimated_improvement": rec_data.get("total_estimated_improvement", ""),
            "sources": [
                "https://platform.openai.com/docs/guides/agents",
                "https://platform.openai.com/docs/guides/tools",
                "https://platform.openai.com/docs/guides/mcp",
                "https://python.langchain.com/docs/introduction/",
                "https://docs.crewai.com/introduction",
            ],
            "band_messages": len(band.message_log),
            "guild_run_id": guild_run_id,
            "actian_connected": actian.is_connected,
        }

        # Publish to cited.md
        publish(result, iteration)

        band.broadcast_complete(session_id, rec_data.get("executive_summary", "")[:200])

        return result
