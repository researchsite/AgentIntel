const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function analyzeQuery(query: string, continuous = false) {
  const res = await fetch(`${API}/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, continuous }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function stopLoop() {
  await fetch(`${API}/stop`, { method: "POST" });
}

export async function getStatus() {
  const res = await fetch(`${API}/status`);
  return res.json();
}

export async function getLatestResult() {
  const res = await fetch(`${API}/result`);
  if (!res.ok) return null;
  return res.json();
}

export async function getHealth() {
  const res = await fetch(`${API}/health`);
  return res.json();
}

export async function getLearnings() {
  const res = await fetch(`${API}/learnings`);
  return res.json();
}

export function connectStream(onMessage: (event: any) => void): () => void {
  const es = new EventSource(`${API}/stream`);
  es.onmessage = (e) => {
    try { onMessage(JSON.parse(e.data)); } catch {}
  };
  return () => es.close();
}
