function formatInr(n) {
  return `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export function KpiStrip({ incidents }) {
  const total = incidents.length;
  const totalExposure = incidents.reduce((sum, i) => sum + Number(i.exposure_inr || 0), 0);
  const escalatedCount = incidents.filter((i) => i.escalated_to_human).length;
  const autoResolvedPct = total ? Math.round(((total - escalatedCount) / total) * 100) : 0;
  const avgConfidence = total
    ? Math.round(incidents.reduce((s, i) => s + (i.confidence_pct || 0), 0) / total)
    : 0;

  const cards = [
    { label: "Investigations", value: total },
    { label: "Total Exposure", value: formatInr(totalExposure) },
    { label: "Auto-Resolved", value: `${autoResolvedPct}%` },
    { label: "Needs Human Review", value: escalatedCount, accent: escalatedCount > 0 },
    { label: "Avg. Confidence", value: `${avgConfidence}%` },
  ];

  return (
    <div className="kpi-strip">
      {cards.map((c) => (
        <div className="kpi-card" key={c.label}>
          <div className="kpi-value mono" style={c.accent ? { color: "var(--danger)" } : undefined}>
            {c.value}
          </div>
          <div className="kpi-label">{c.label}</div>
        </div>
      ))}
    </div>
  );
}
