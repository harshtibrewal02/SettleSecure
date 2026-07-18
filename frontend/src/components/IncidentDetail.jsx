import { useEffect, useState } from "react";
import { getIncident, overrideIncident } from "../api.js";
import { SeverityChip, StatusChip } from "./SeverityChip.jsx";

export function IncidentDetail({ investigationId, onClose, onReviewed }) {
  const [incident, setIncident] = useState(null);
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    getIncident(investigationId).then(setIncident);
  }, [investigationId]);

  async function submitReview(decision) {
    setSubmitting(true);
    const updated = await overrideIncident(investigationId, decision, note);
    setIncident(updated);
    setSubmitting(false);
    onReviewed?.();
  }

  if (!incident) return null;

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <div>
            <div className="mono drawer-title">{incident.batch_id}</div>
            <div className="drawer-subline">
              <SeverityChip severity={incident.severity} />
              <StatusChip escalatedToHuman={incident.escalated_to_human} reviewed={incident.reviewed} />
            </div>
          </div>
          <button className="btn-ghost" onClick={onClose}>Close</button>
        </div>

        <pre className="report-box">{incident.final_report}</pre>

        <details className="raw-narrative">
          <summary>Full root-cause narrative</summary>
          <p>{incident.root_cause_narrative}</p>
        </details>

        {incident.escalated_to_human && !incident.reviewed && (
          <div className="review-panel">
            <div className="review-label">This case needs human review before further action.</div>
            <textarea
              className="text-input"
              placeholder="Reviewer note (optional)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            <div className="review-actions">
              <button className="btn-primary" disabled={submitting} onClick={() => submitReview("approved")}>
                Approve escalation
              </button>
              <button className="btn-danger" disabled={submitting} onClick={() => submitReview("rejected")}>
                Reject / false alarm
              </button>
            </div>
          </div>
        )}

        {incident.reviewed && (
          <div className="reviewed-note mono">
            Reviewed → {incident.reviewer_decision}
            {incident.reviewer_note && ` — "${incident.reviewer_note}"`}
          </div>
        )}
      </div>
    </div>
  );
}
