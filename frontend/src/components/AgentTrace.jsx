import { useState } from "react";
import { streamInvestigation, listIncidents } from "../api.js";
import { SeverityChip } from "./SeverityChip.jsx";

const STAGES = [
  { key: "retrieval", label: "Retrieval Agent", description: "Fetching batch, transaction & merchant data" },
  { key: "graph_reasoning", label: "Graph Reasoning Agent", description: "Finding shared attributes across affected merchants" },
  { key: "financial_analysis", label: "Financial Analysis Agent", description: "Computing severity & confidence" },
  { key: "action", label: "Action Agent", description: "Deciding and executing the response" },
  { key: "report", label: "Report Agent", description: "Writing the final incident report" },
];

function formatInr(n) {
  return `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

function StageBody({ stageKey, data }) {
  if (!data) return null;
  if (stageKey === "retrieval") {
    return (
      <div className="stage-body mono">
        <div>bank: {data.batch_details?.bank_id}</div>
        <div>status: {data.batch_details?.status}</div>
        <div>affected merchants: {data.batch_details?.affected_merchant_count}</div>
        <div>exposure: {formatInr(data.batch_details?.total_exposure_inr)}</div>
      </div>
    );
  }
  if (stageKey === "graph_reasoning") {
    const cluster = data.shared_attributes?.shared_attribute_clusters?.[0];
    return (
      <div className="stage-body">
        {cluster && (
          <div className="mono cluster-line">
            shared cluster → bank={cluster.bank} · firmware={cluster.firmware} · region={cluster.region} · count={cluster.count}
          </div>
        )}
        <div className="mono cluster-line">
          {data.matching_past_incidents?.matching_incident_count ?? 0} matching historical incidents found
        </div>
        {data.root_cause_narrative && <p className="narrative">{data.root_cause_narrative}</p>}
      </div>
    );
  }
  if (stageKey === "financial_analysis") {
    return (
      <div className="stage-body">
        <SeverityChip severity={data.severity} />
        <span className="mono confidence-line">confidence: {data.confidence_pct}%</span>
      </div>
    );
  }
  if (stageKey === "action") {
    const delivered = data.action_results?.[0]?.delivered_to_slack;
    return (
      <div className="stage-body mono">
        <div>decision: {data.decision}</div>
        <div>escalated to human: {String(data.escalated_to_human)}</div>
        <div>slack delivered: {String(!!delivered)}</div>
      </div>
    );
  }
  if (stageKey === "report") {
    return <pre className="report-box">{data.final_report}</pre>;
  }
  return null;
}

export function AgentTrace({ onSaved }) {
  const [batchId, setBatchId] = useState("BATCH-18A");
  const [running, setRunning] = useState(false);
  const [stageData, setStageData] = useState({});
  const [activeIdx, setActiveIdx] = useState(-1);
  const [error, setError] = useState(null);
  const [investigationId, setInvestigationId] = useState(null);
  const [priorInvestigations, setPriorInvestigations] = useState(null); // null = not checked yet
  const [checking, setChecking] = useState(false);

  async function handleInvestigateClick() {
    setChecking(true);
    setError(null);
    try {
      const prior = await listIncidents({ batchId });
      if (prior.length > 0) {
        setPriorInvestigations(prior);   // show the warning, wait for confirmation
      } else {
        runInvestigation();
      }
    } catch (e) {
      setError("Could not check for prior investigations - is the backend running?");
    } finally {
      setChecking(false);
    }
  }

  function runInvestigation() {
    setPriorInvestigations(null);
    setStageData({});
    setActiveIdx(0);
    setError(null);
    setInvestigationId(null);
    setRunning(true);

    streamInvestigation(batchId, {
      onEvent(name, data) {
        if (name === "error") {
          setError(data.error);
          setRunning(false);
          return;
        }
        if (name === "done") {
          setActiveIdx(STAGES.length);
          setInvestigationId(data.investigation_id);
          setRunning(false);
          onSaved?.();
          return;
        }
        const idx = STAGES.findIndex((s) => s.key === name);
        setStageData((prev) => ({ ...prev, [name]: data }));
        setActiveIdx(idx + 1);
      },
    });
  }

  return (
    <div className="panel">
      <div className="trigger-row">
        <input
          className="text-input mono"
          value={batchId}
          onChange={(e) => setBatchId(e.target.value)}
          placeholder="BATCH-18A"
          disabled={running}
        />
        <button className="btn-primary" onClick={handleInvestigateClick} disabled={running || checking || !batchId}>
          {checking ? "Checking…" : running ? "Investigating…" : "Investigate"}
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {priorInvestigations && (
        <div className="duplicate-banner">
          <div className="duplicate-banner-title">
            {priorInvestigations.length} prior investigation{priorInvestigations.length > 1 ? "s" : ""} already exist for {batchId}
          </div>
          <ul className="duplicate-list mono">
            {priorInvestigations.map((p) => (
              <li key={p.investigation_id}>
                {new Date(p.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                {" — "}{p.severity} · {p.confidence_pct}% · {p.decision}
                {p.escalated_to_human && !p.reviewed && " · still awaiting human review"}
              </li>
            ))}
          </ul>
          <div className="duplicate-actions">
            <button className="btn-primary" onClick={runInvestigation}>Investigate anyway</button>
            <button className="btn-ghost" onClick={() => setPriorInvestigations(null)}>Cancel</button>
          </div>
        </div>
      )}

      <div className="trace">
        {STAGES.map((stage, i) => {
          const status = i < activeIdx ? "done" : i === activeIdx && running ? "active" : "pending";
          return (
            <div className="trace-step" key={stage.key}>
              <div className="trace-line">
                <span className={`trace-dot trace-dot-${status}`} />
                {i < STAGES.length - 1 && <span className="trace-connector" />}
              </div>
              <div className="trace-content">
                <div className="trace-label">{stage.label}</div>
                <div className="trace-description">{stage.description}</div>
                <StageBody stageKey={stage.key} data={stageData[stage.key]} />
              </div>
            </div>
          );
        })}
      </div>

      {investigationId && (
        <div className="success-banner mono">
          Investigation saved · id: {investigationId}
        </div>
      )}
    </div>
  );
}