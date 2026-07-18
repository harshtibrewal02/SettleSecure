const API_BASE = "http://localhost:8000";

export function streamInvestigation(batchId, handlers) {
  const es = new EventSource(`${API_BASE}/incidents/stream?batch_id=${encodeURIComponent(batchId)}`);
  const events = ["retrieval", "graph_reasoning", "financial_analysis", "action", "report", "done", "error"];
  events.forEach((name) => {
    es.addEventListener(name, (e) => {
      const data = JSON.parse(e.data);
      handlers.onEvent?.(name, data);
      if (name === "done" || name === "error") es.close();
    });
  });
  es.onerror = () => {
    handlers.onEvent?.("error", { error: "Connection to the investigation stream was lost." });
    es.close();
  };
  return () => es.close();
}

export async function listIncidents({ escalatedToHuman, reviewed, batchId } = {}) {
  const params = new URLSearchParams();
  if (escalatedToHuman !== undefined) params.set("escalated_to_human", escalatedToHuman);
  if (reviewed !== undefined) params.set("reviewed", reviewed);
  if (batchId !== undefined) params.set("batch_id", batchId);
  const res = await fetch(`${API_BASE}/incidents?${params}`);
  if (!res.ok) throw new Error("Failed to load incidents");
  return res.json();
}

export async function getIncident(id) {
  const res = await fetch(`${API_BASE}/incidents/${id}`);
  if (!res.ok) throw new Error("Failed to load incident");
  return res.json();
}

export async function overrideIncident(id, decision, note) {
  const res = await fetch(`${API_BASE}/incidents/${id}/override`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, note }),
  });
  if (!res.ok) throw new Error("Failed to submit review");
  return res.json();
}