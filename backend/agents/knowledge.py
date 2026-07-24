"""Knowledge Graph Agent — builds concept relationships across all docs."""
import networkx as nx
from agents.base import BaseAgent


class KnowledgeAgent(BaseAgent):
    name = "knowledge_agent"

    CORE_CONCEPTS = [
        "Agent", "Tool Calling", "MCP", "Memory", "Tracing",
        "Handoff", "Guardrail", "Streaming", "Structured Output",
        "RAG", "Vector Store", "Knowledge Base", "Workflow",
        "Multi-Agent", "Orchestration", "Context Management",
    ]

    SYSTEM = """You are a knowledge graph builder. Given documentation content from multiple sources,
identify which AI agent concepts are covered and how thoroughly.

For each concept, assess:
- coverage: "missing", "partial", "good", "excellent"
- has_example: true/false
- has_tutorial: true/false
- clarity: 1-10

Respond with valid JSON only:
{
  "concepts": [
    {
      "concept": "concept name",
      "coverage": "missing|partial|good|excellent",
      "has_example": true/false,
      "has_tutorial": true/false,
      "clarity": 1-10,
      "present_in": ["OpenAI", "LangChain", "CrewAI"],
      "missing_from": ["OpenAI"]
    }
  ],
  "relationships": [
    {"from": "concept_a", "to": "concept_b", "relation": "requires|enables|extends"}
  ]
}"""

    def run(self, context: dict) -> dict:
        website_data = context.get("website_data", {})
        competitor_data = context.get("competitor_data", {})
        focus = context.get("focus", {}).get("knowledge_agent", "all concepts")

        self.emit("start", {"focus": focus, "concepts": self.CORE_CONCEPTS})

        # Summarize all sources for the LLM
        target_concepts = website_data.get("concepts", [])
        competitor_concepts = {
            name: data.get("concepts", [])
            for name, data in competitor_data.items()
        }

        summary = f"""Target (OpenAI) covers: {', '.join(target_concepts[:20])}

Competitor coverage:
""" + "\n".join(
            f"- {name}: {', '.join(concepts[:15])}"
            for name, concepts in competitor_concepts.items()
        )

        raw = self._llm(
            self.SYSTEM,
            f"Core concepts to assess: {', '.join(self.CORE_CONCEPTS)}\n\n"
            f"Documentation coverage:\n{summary}\n\n"
            f"Focus: {focus}",
        )

        try:
            graph_data = self._parse_json(raw)
        except Exception:
            graph_data = {"concepts": [], "relationships": []}

        # Build NetworkX graph
        G = nx.DiGraph()
        for c in graph_data.get("concepts", []):
            G.add_node(c["concept"], **{k: v for k, v in c.items() if k != "concept"})
        for rel in graph_data.get("relationships", []):
            G.add_edge(rel["from"], rel["to"], relation=rel.get("relation", "relates"))

        graph_data["node_count"] = G.number_of_nodes()
        graph_data["edge_count"] = G.number_of_edges()
        graph_data["graph_nodes"] = [
            {"id": n, **G.nodes[n]} for n in G.nodes
        ]
        graph_data["graph_edges"] = [
            {"from": u, "to": v, "relation": G.edges[u, v].get("relation")}
            for u, v in G.edges
        ]

        self.emit("done", {"nodes": graph_data["node_count"], "edges": graph_data["edge_count"]})
        return graph_data
