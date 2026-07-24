"use client";
import { useState, useEffect, useRef, useCallback } from "react";
import { analyzeQuery, stopLoop, connectStream, getHealth, getLearnings, getLatestResult } from "@/lib/api";

const AGENT_ICONS: Record<string, string> = {
  planner: "🧭",
  website_agent: "🌐",
  competitor_agent: "🔍",
  knowledge_agent: "🧠",
  geo_agent: "📡",
  gap_agent: "🕳️",
  recommendation_agent: "🎯",
  orchestrator: "⚡",
};

const SAMPLE_QUERIES = [
  "What documentation should OpenAI improve to compete with LangChain?",
  "Which framework has the best MCP documentation?",
  "What content is OpenAI missing compared to competitors?",
  "Which framework is easiest for beginners?",
  "If you were OpenAI's docs team, what are the top 5 content improvements?",
];

type Step = { agent: string; status: string; summary: string; ts: number };
type Recommendation = {
  rank: number; title: string; description: string;
  impact: string; effort: string; improvement: string; time_estimate: string; content_type: string;
};
type Gap = { type: string; title: string; description: string; missing_in: string; present_in: string; priority: string };

export default function Home() {
  const [query, setQuery] = useState("");
  const [running, setRunning] = useState(false);
  const [continuous, setContinuous] = useState(false);
  const [steps, setSteps] = useState<Step[]>([]);
  const [result, setResult] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [learnings, setLearnings] = useState<string[]>([]);
  const [activeTab, setActiveTab] = useState<"trace" | "gaps" | "recs" | "graph" | "evolution">("trace");
  const streamRef = useRef<(() => void) | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => { getHealth().then(setHealth).catch(() => {}); }, []);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [steps]);

  const startStream = useCallback(() => {
    if (streamRef.current) streamRef.current();
    streamRef.current = connectStream((event) => {
      if (event.type === "ping") return;

      // When the orchestrator signals done, fetch the full result
      if (event.agent === "orchestrator" && event.status === "done") {
        getLatestResult().then((r) => { if (r) setResult(r); });
        if (!continuous) { setRunning(false); getLearnings().then((l) => setLearnings(l.learnings || [])); }
        return;
      }
      if (event.agent === "orchestrator" && event.status === "error") {
        setRunning(false);
        setSteps((prev) => [...prev, { agent: "orchestrator", status: "error", summary: event.summary || "Swarm error", ts: event.ts }]);
        return;
      }

      setSteps((prev) => {
        const idx = prev.findIndex((s) => s.agent === event.agent);
        if (idx >= 0) {
          const next = [...prev];
          next[idx] = { ...next[idx], ...event };
          return next;
        }
        return [...prev, event];
      });
    });
  }, [continuous]);

  const handleAnalyze = async () => {
    if (!query.trim()) return;
    setRunning(true); setSteps([]); setResult(null);
    startStream();
    try {
      await analyzeQuery(query, continuous);
      // /analyze returns {"status":"started"} immediately — results come via SSE
    } catch (e: any) { setRunning(false); alert(e.message); }
  };

  const handleStop = async () => { await stopLoop(); setRunning(false); if (streamRef.current) streamRef.current(); };

  const impactColor = (i: string) => ({ critical: "bg-red-500", high: "bg-orange-500", medium: "bg-yellow-500", low: "bg-green-500" }[i] || "bg-gray-500");
  const priorityBadge = (p: string) => `border text-xs px-2 py-0.5 rounded-full ${{ high: "text-red-400 border-red-400", medium: "text-yellow-400 border-yellow-400", low: "text-green-400 border-green-400" }[p] || "text-gray-400 border-gray-400"}`;

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100 font-mono">
      {/* Header */}
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-white">AgentIntel <span className="text-blue-400">⚡ Swarm</span></h1>
          <p className="text-xs text-gray-500 mt-0.5">Website Intelligence · AEO/GEO · Competitive Analysis</p>
        </div>
        <div className="flex gap-3 text-xs">
          {health && (<>
            <span className={`px-2 py-1 rounded ${health.ollama ? "bg-green-900 text-green-300" : "bg-red-900 text-red-300"}`}>Ollama {health.ollama ? "✓" : "✗"}</span>
            <span className={`px-2 py-1 rounded ${health.band_connected ? "bg-blue-900 text-blue-300" : "bg-gray-800 text-gray-500"}`}>Band {health.band_connected ? "✓" : "–"}</span>
            <span className={`px-2 py-1 rounded ${health.guild_connected ? "bg-purple-900 text-purple-300" : "bg-gray-800 text-gray-500"}`}>Guild.ai {health.guild_connected ? "✓" : "–"}</span>
            <span className={`px-2 py-1 rounded ${health.actian_connected ? "bg-indigo-900 text-indigo-300" : "bg-gray-800 text-gray-500"}`}>Actian {health.actian_connected ? "✓" : "–"}</span>
          </>)}
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-6 py-6 space-y-6">
        {/* Query input */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <label className="text-xs text-gray-400 mb-2 block">Intelligence Query</label>
          <div className="flex gap-3">
            <input
              className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-3 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-blue-500"
              placeholder="What documentation should OpenAI improve?"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !running && handleAnalyze()}
            />
            <label className="flex items-center gap-2 text-xs text-gray-400 cursor-pointer whitespace-nowrap">
              <input type="checkbox" checked={continuous} onChange={(e) => setContinuous(e.target.checked)} className="accent-blue-500" />
              Loop (self-evolve)
            </label>
            {!running
              ? <button onClick={handleAnalyze} disabled={!query.trim()} className="bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white px-5 py-3 rounded-lg text-sm font-medium transition">Run Swarm</button>
              : <button onClick={handleStop} className="bg-red-700 hover:bg-red-600 text-white px-5 py-3 rounded-lg text-sm font-medium transition">Stop</button>
            }
          </div>
          <div className="flex flex-wrap gap-2 mt-3">
            {SAMPLE_QUERIES.map((q) => (
              <button key={q} onClick={() => setQuery(q)} className="text-xs bg-gray-800 hover:bg-gray-700 border border-gray-700 text-gray-400 hover:text-gray-200 px-3 py-1.5 rounded-full transition">
                {q.slice(0, 58)}…
              </button>
            ))}
          </div>
        </div>

        {/* Main content */}
        {(steps.length > 0 || result) && (
          <div className="grid grid-cols-3 gap-4">
            {/* Agent trace sidebar */}
            <div className="col-span-1 bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-gray-800 text-xs font-semibold text-gray-400 flex items-center justify-between">
                <span>SWARM AGENTS</span>
                {running && <span className="text-blue-400 animate-pulse">● live</span>}
              </div>
              <div className="p-4 space-y-3 max-h-[600px] overflow-y-auto">
                {steps.map((step, i) => (
                  <div key={i} className={`flex gap-3 p-3 rounded-lg text-sm ${step.status === "done" ? "bg-gray-800/50" : "bg-blue-900/20 border border-blue-800/50"}`}>
                    <span className="text-lg">{AGENT_ICONS[step.agent] || "🤖"}</span>
                    <div>
                      <div className="font-medium text-white text-xs">{step.agent}</div>
                      <div className="text-gray-400 text-xs mt-0.5">{step.summary}</div>
                      <div className={`text-xs mt-1 ${step.status === "done" ? "text-green-400" : "text-blue-400 animate-pulse"}`}>
                        {step.status === "done" ? "✓ done" : "⏳ running"}
                      </div>
                    </div>
                  </div>
                ))}
                <div ref={bottomRef} />
              </div>
            </div>

            {/* Results panel */}
            <div className="col-span-2 bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
              <div className="flex border-b border-gray-800 text-xs">
                {(["trace", "recs", "gaps", "graph", "evolution"] as const).map((tab) => (
                  <button key={tab} onClick={() => setActiveTab(tab)}
                    className={`px-4 py-3 font-medium transition ${activeTab === tab ? "text-blue-400 border-b-2 border-blue-400" : "text-gray-500 hover:text-gray-300"}`}>
                    {tab === "recs" ? "Recommendations" : tab === "graph" ? "Knowledge Graph" : tab.charAt(0).toUpperCase() + tab.slice(1)}
                  </button>
                ))}
              </div>

              <div className="p-5 max-h-[600px] overflow-y-auto">
                {/* Overview tab */}
                {activeTab === "trace" && result && (
                  <div className="space-y-3">
                    {result.executive_summary && (
                      <div className="bg-blue-900/20 border border-blue-800/40 rounded-lg p-4 text-sm text-blue-100">
                        <div className="text-xs text-blue-400 font-semibold mb-1">EXECUTIVE SUMMARY</div>
                        {result.executive_summary}
                      </div>
                    )}
                    <div className="grid grid-cols-3 gap-3 text-center">
                      {[["Recommendations", result.recommendations?.length ?? 0], ["Content Gaps", result.gaps?.length ?? 0], ["Avg GEO Score", result.avg_geo_score ?? "–"]].map(([label, val]) => (
                        <div key={label as string} className="bg-gray-800 rounded-lg p-3">
                          <div className="text-2xl font-bold text-white">{val}</div>
                          <div className="text-xs text-gray-400">{label}</div>
                        </div>
                      ))}
                    </div>
                    {result.total_estimated_improvement && (
                      <div className="text-center text-green-400 font-bold text-lg">Estimated improvement: {result.total_estimated_improvement}</div>
                    )}
                    {result.quick_wins?.length > 0 && (
                      <div>
                        <div className="text-xs text-gray-400 font-semibold mb-2">QUICK WINS</div>
                        {result.quick_wins.map((w: string, i: number) => (
                          <div key={i} className="text-sm text-green-300 bg-green-900/20 rounded px-3 py-2 mb-1">⚡ {w}</div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
                {activeTab === "trace" && !result && (
                  <div className="text-gray-500 text-sm text-center py-10">Waiting for swarm to complete…</div>
                )}

                {/* Recommendations */}
                {activeTab === "recs" && (
                  <div className="space-y-4">
                    {(result?.recommendations || []).map((rec: Recommendation) => (
                      <div key={rec.rank} className="border border-gray-700 rounded-lg p-4">
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                              <span className="text-gray-500 text-xs">#{rec.rank}</span>
                              <span className={`text-xs text-white px-2 py-0.5 rounded ${impactColor(rec.impact)}`}>{rec.impact}</span>
                              <span className="text-xs text-gray-500">{rec.content_type}</span>
                            </div>
                            <div className="font-medium text-white text-sm">{rec.title}</div>
                            <div className="text-gray-400 text-xs mt-1">{rec.description}</div>
                          </div>
                          <div className="text-right text-xs shrink-0">
                            <div className="text-green-400 font-bold">{rec.improvement}</div>
                            <div className="text-gray-500 mt-1">{rec.time_estimate}</div>
                            <div className="text-gray-600 mt-0.5">effort: {rec.effort}</div>
                          </div>
                        </div>
                      </div>
                    ))}
                    {!result?.recommendations?.length && <div className="text-gray-500 text-sm text-center py-10">Run the swarm to see recommendations</div>}
                  </div>
                )}

                {/* Gaps */}
                {activeTab === "gaps" && (
                  <div className="space-y-3">
                    {(result?.gaps || []).map((gap: Gap, i: number) => (
                      <div key={i} className="border border-gray-700 rounded-lg p-4">
                        <div className="flex items-center gap-2 mb-1">
                          <span className={priorityBadge(gap.priority)}>{gap.priority}</span>
                          <span className="text-xs text-gray-500">{gap.type?.replace(/_/g, " ")}</span>
                        </div>
                        <div className="font-medium text-white text-sm">{gap.title}</div>
                        <div className="text-gray-400 text-xs mt-1">{gap.description}</div>
                        <div className="flex gap-4 mt-2 text-xs">
                          <span className="text-red-400">Missing in: {gap.missing_in}</span>
                          <span className="text-green-400">Present in: {gap.present_in}</span>
                        </div>
                      </div>
                    ))}
                    {!result?.gaps?.length && <div className="text-gray-500 text-sm text-center py-10">Run the swarm to see content gaps</div>}
                  </div>
                )}

                {/* Knowledge graph */}
                {activeTab === "graph" && (
                  <div className="space-y-3">
                    <div className="text-xs text-gray-400 mb-3">{result?.concepts?.length ?? 0} concepts · {result?.knowledge_graph?.edge_count ?? 0} relationships</div>
                    {(result?.concepts || []).map((c: any, i: number) => (
                      <div key={i} className="flex items-center gap-3 border border-gray-700 rounded-lg p-3">
                        <div className={`w-2 h-2 rounded-full shrink-0 ${c.coverage === "excellent" ? "bg-green-400" : c.coverage === "good" ? "bg-blue-400" : c.coverage === "partial" ? "bg-yellow-400" : "bg-red-400"}`} />
                        <div className="flex-1">
                          <div className="font-medium text-white text-sm">{c.concept}</div>
                          <div className="flex gap-3 mt-0.5 text-xs text-gray-500">
                            <span>coverage: {c.coverage}</span>
                            {c.has_example && <span className="text-green-400">has example</span>}
                            {c.has_tutorial && <span className="text-blue-400">has tutorial</span>}
                          </div>
                        </div>
                        {c.missing_from?.length > 0 && <span className="text-xs text-red-400">missing: {c.missing_from?.join(", ")}</span>}
                      </div>
                    ))}
                    {!result?.concepts?.length && <div className="text-gray-500 text-sm text-center py-10">Run the swarm to see the knowledge graph</div>}
                  </div>
                )}

                {/* Evolution */}
                {activeTab === "evolution" && (
                  <div className="space-y-4">
                    {result?.evolution ? (<>
                      <div className="grid grid-cols-2 gap-3">
                        <div className="bg-gray-800 rounded-lg p-4 text-center">
                          <div className="text-3xl font-bold text-blue-400">{result.evolution.quality_score}/10</div>
                          <div className="text-xs text-gray-400 mt-1">Quality Score</div>
                        </div>
                        <div className="bg-gray-800 rounded-lg p-4 text-center">
                          <div className="text-3xl font-bold text-green-400">{result.evolution.delta}</div>
                          <div className="text-xs text-gray-400 mt-1">Delta vs Previous</div>
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-gray-400 font-semibold mb-2">QUALITY HISTORY</div>
                        <div className="flex gap-2 items-end h-16">
                          {(result.evolution.history || []).map((s: number, i: number) => (
                            <div key={i} className="flex-1 bg-blue-500 rounded-sm transition-all" style={{ height: `${(s / 10) * 100}%` }} title={`${s}/10`} />
                          ))}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-gray-400 font-semibold mb-2">NEXT FOCUS</div>
                        <div className="text-sm text-gray-300 bg-gray-800 rounded-lg p-3">{result.evolution.next_focus}</div>
                      </div>
                    </>) : (
                      <div>
                        <div className="text-xs text-gray-400 font-semibold mb-2">ACCUMULATED LEARNINGS ({learnings.length})</div>
                        <div className="space-y-1">
                          {learnings.slice(-10).map((l, i) => (
                            <div key={i} className="text-xs text-gray-400 bg-gray-800 rounded px-3 py-2">{l}</div>
                          ))}
                          {!learnings.length && <div className="text-gray-500 text-sm text-center py-10">Run loop mode to accumulate learnings</div>}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Footer */}
        <footer className="border-t border-gray-800 pt-4 flex items-center justify-between text-xs text-gray-600">
          <span>AgentIntel · Website Intelligence Swarm</span>
          <div className="flex gap-4">
            <span className="text-purple-500">Guild.ai — orchestration</span>
            <span className="text-blue-500">Band — agent messaging</span>
            <span className="text-indigo-500">Actian — knowledge storage</span>
          </div>
          <span>Ollama · qwen2.5:7b · llama3.2:3b</span>
        </footer>
      </div>
    </div>
  );
}
