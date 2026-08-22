export default function StatTile({ label, value, unit }) {
  return (
    <div
      style={{
        background: "var(--surface-1)",
        border: "1px solid var(--border)",
        borderRadius: 8,
        padding: "10px 14px",
        flex: 1,
      }}
    >
      <div style={{ fontSize: 11, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: 0.4 }}>
        {label}
      </div>
      <div style={{ fontSize: 22, fontWeight: 600, color: "var(--text-primary)", fontVariantNumeric: "tabular-nums" }}>
        {value ?? "—"}
        {value != null && unit && (
          <span style={{ fontSize: 13, fontWeight: 400, color: "var(--text-secondary)" }}> {unit}</span>
        )}
      </div>
    </div>
  );
}
