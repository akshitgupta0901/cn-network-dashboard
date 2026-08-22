import StatusBadge from "./StatusBadge";

export default function DeviceList({ devices, selectedIp, onSelect }) {
  const sorted = [...devices].sort((a, b) => {
    if (a.is_gateway !== b.is_gateway) return a.is_gateway ? -1 : 1;
    if (a.is_self !== b.is_self) return a.is_self ? -1 : 1;
    return a.ip.localeCompare(b.ip, undefined, { numeric: true });
  });

  return (
    <div style={{ overflowY: "auto", height: "100%" }}>
      {sorted.length === 0 && (
        <p style={{ color: "var(--text-muted)", fontSize: 13, padding: "0 16px" }}>
          Scanning LAN for devices…
        </p>
      )}
      {sorted.map((d) => (
        <button
          key={d.ip}
          onClick={() => onSelect(d.ip)}
          style={{
            display: "block",
            width: "100%",
            textAlign: "left",
            background: d.ip === selectedIp ? "var(--surface-2)" : "transparent",
            border: "none",
            borderBottom: "1px solid var(--border)",
            padding: "10px 16px",
            cursor: "pointer",
            color: "var(--text-primary)",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <span style={{ fontWeight: 600, fontSize: 13 }}>
              {d.hostname || d.ip}
              {d.is_gateway && (
                <span style={{ color: "var(--text-muted)", fontWeight: 400 }}> · gateway</span>
              )}
              {d.is_self && (
                <span style={{ color: "var(--text-muted)", fontWeight: 400 }}> · this host</span>
              )}
            </span>
            <StatusBadge status={d.status} />
          </div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
            {d.ip} · {d.mac}
          </div>
          <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
            {d.latency_ms != null ? `${d.latency_ms} ms` : "— ms"}
            {"  ·  "}
            loss {d.packet_loss_pct}%
          </div>
        </button>
      ))}
    </div>
  );
}
