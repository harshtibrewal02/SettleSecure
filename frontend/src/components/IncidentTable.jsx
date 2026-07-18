import { SeverityChip, StatusChip } from "./SeverityChip.jsx";

function formatInr(n) {
  return `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

function formatDate(d) {
  return new Date(d).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export function IncidentTable({ incidents, onSelect, emptyLabel }) {
  if (!incidents.length) {
    return <div className="empty-state">{emptyLabel || "No incidents to show."}</div>;
  }
  return (
    <table className="incident-table">
      <thead>
        <tr>
          <th>Batch</th>
          <th>Severity</th>
          <th>Confidence</th>
          <th>Exposure</th>
          <th>Merchants</th>
          <th>Decision</th>
          <th>Status</th>
          <th>When</th>
        </tr>
      </thead>
      <tbody>
        {incidents.map((i) => (
          <tr key={i.investigation_id} onClick={() => onSelect(i.investigation_id)}>
            <td className="mono">{i.batch_id}</td>
            <td><SeverityChip severity={i.severity} /></td>
            <td className="mono">{i.confidence_pct}%</td>
            <td className="mono">{formatInr(i.exposure_inr)}</td>
            <td className="mono">{i.affected_merchant_count}</td>
            <td className="mono">{i.decision}</td>
            <td><StatusChip escalatedToHuman={i.escalated_to_human} reviewed={i.reviewed} /></td>
            <td className="mono muted">{formatDate(i.created_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
