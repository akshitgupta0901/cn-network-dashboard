const STATUS_META = {
  online: { color: "var(--status-good)", icon: "●", label: "Online" },
  degraded: { color: "var(--status-warning)", icon: "▲", label: "Degraded" },
  offline: { color: "var(--status-critical)", icon: "■", label: "Offline" },
  unknown: { color: "var(--status-unknown)", icon: "○", label: "Unknown" },
};

export default function StatusBadge({ status }) {
  const meta = STATUS_META[status] ?? STATUS_META.unknown;
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        fontSize: 12,
        fontWeight: 600,
        color: meta.color,
      }}
    >
      <span aria-hidden="true">{meta.icon}</span>
      {meta.label}
    </span>
  );
}
