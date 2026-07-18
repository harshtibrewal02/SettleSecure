export function SeverityChip({ severity }) {
  const styles = {
    HIGH: { color: "var(--severity-high)", background: "var(--severity-high-dim)" },
    MEDIUM: { color: "var(--severity-medium)", background: "var(--severity-medium-dim)" },
    LOW: { color: "var(--severity-low)", background: "var(--severity-low-dim)" },
  };
  const s = styles[severity] || styles.MEDIUM;
  return (
    <span className="chip mono" style={{ color: s.color, background: s.background }}>
      {severity}
    </span>
  );
}

export function StatusChip({ escalatedToHuman, reviewed }) {
  if (!escalatedToHuman) {
    return (
      <span className="chip mono" style={{ color: "var(--success)", background: "var(--success-dim)" }}>
        AUTO-RESOLVED
      </span>
    );
  }
  if (reviewed) {
    return (
      <span className="chip mono" style={{ color: "var(--text-muted)", background: "var(--border)" }}>
        REVIEWED
      </span>
    );
  }
  return (
    <span className="chip mono" style={{ color: "var(--danger)", background: "var(--danger-dim)" }}>
      NEEDS REVIEW
    </span>
  );
}
