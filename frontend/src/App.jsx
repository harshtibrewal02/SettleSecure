import { useEffect, useState, useCallback } from "react";
import { listIncidents } from "./api.js";
import { KpiStrip } from "./components/KpiStrip.jsx";
import { AgentTrace } from "./components/AgentTrace.jsx";
import { IncidentTable } from "./components/IncidentTable.jsx";
import { IncidentDetail } from "./components/IncidentDetail.jsx";
import "./App.css";

const TABS = [
  { key: "live", label: "Live Investigation" },
  { key: "escalated", label: "Escalated to Human" },
  { key: "archive", label: "Reports Archive" },
];

export default function App() {
  const [tab, setTab] = useState("live");
  const [allIncidents, setAllIncidents] = useState([]);
  const [selectedId, setSelectedId] = useState(null);

  const refresh = useCallback(() => {
    listIncidents().then(setAllIncidents).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 8000);
    return () => clearInterval(interval);
  }, [refresh]);

  const escalatedIncidents = allIncidents.filter((i) => i.escalated_to_human && !i.reviewed);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="wordmark mono">SETTLEMENT SENTINEL</div>
        <div className="wordmark-subtitle">Agentic root-cause investigation for merchant settlement failures</div>
      </header>

      <KpiStrip incidents={allIncidents} />

      <nav className="tab-bar">
        {TABS.map((t) => (
          <button
            key={t.key}
            className={`tab-btn ${tab === t.key ? "tab-btn-active" : ""}`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
            {t.key === "escalated" && escalatedIncidents.length > 0 && (
              <span className="tab-badge">{escalatedIncidents.length}</span>
            )}
          </button>
        ))}
      </nav>

      <main className="tab-content">
        {tab === "live" && <AgentTrace onSaved={refresh} />}

        {tab === "escalated" && (
          <IncidentTable
            incidents={escalatedIncidents}
            onSelect={setSelectedId}
            emptyLabel="Nothing needs human review right now."
          />
        )}

        {tab === "archive" && (
          <IncidentTable
            incidents={allIncidents}
            onSelect={setSelectedId}
            emptyLabel="No investigations yet - run one from the Live Investigation tab."
          />
        )}
      </main>

      {selectedId && (
        <IncidentDetail
          investigationId={selectedId}
          onClose={() => setSelectedId(null)}
          onReviewed={() => {
            refresh();
            setSelectedId(null);
          }}
        />
      )}
    </div>
  );
}
