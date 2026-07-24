# KnowledgeAgent — `backend/agents/knowledge.py`

## Role
Builds a concept knowledge graph using NetworkX. For each of 16 core AI agent concepts, it assesses coverage quality across OpenAI, LangChain, and CrewAI. Also identifies relationships between concepts (e.g. "Tool Calling enables MCP").

## Core Concepts Assessed
Agent, Tool Calling, MCP, Memory, Tracing, Handoff, Guardrail, Streaming, Structured Output, RAG, Vector Store, Knowledge Base, Workflow, Multi-Agent, Orchestration, Context Management

## Logic

```
website_data.concepts + competitor_data[name].concepts
  → build text summary of cross-source coverage
  → LLM (2048 max_tokens) → JSON with concept nodes + relationship edges
  → NetworkX DiGraph construction
  → return graph_nodes, graph_edges, node_count, edge_count
```

### Why max_tokens matters
With 16 concepts × 7 fields + ~17 relationship edges, the JSON response can exceed 1500 tokens. Setting `max_tokens=512` caused silent truncation and empty results. Fixed at 2048.

### NetworkX Graph
- Nodes = concepts with attributes: coverage, has_example, has_tutorial, clarity, present_in, missing_from
- Edges = directed relationships: `requires`, `enables`, `extends`
- The graph is serialized as node/edge lists for JSON transport to the frontend

## Output shape
```json
{
  "concepts": [
    {
      "concept": "Agent",
      "coverage": "good",
      "has_example": true,
      "has_tutorial": true,
      "clarity": 8,
      "present_in": ["OpenAI", "LangChain", "CrewAI"],
      "missing_from": []
    }
  ],
  "relationships": [
    { "from": "Tool Calling", "to": "MCP", "relation": "enables" }
  ],
  "node_count": 23,
  "edge_count": 17,
  "graph_nodes": [...],
  "graph_edges": [...]
}
```
