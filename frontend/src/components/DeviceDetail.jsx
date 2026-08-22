import StatusBadge from "./StatusBadge";
import StatTile from "./StatTile";
import LatencyChart from "./LatencyChart";
import LossChart from "./LossChart";

export default function DeviceDetail({ device }) {
  if (!device) {
    return (
      <div style={{ padding: 24, color: "var(--text-muted)", fontSize: 13 }}>
        Select a device from the list or topology to see details.
      </div>
    );
  }

  return (
    <div style={{ padding: 20, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <h2 style={{ margin: 0, fontSize: 18 }}>{device.hostname || device.ip}</h2>
        <StatusBadge status={device.status} />
      </div>
      <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 4 }}>
        {device.ip} · {device.mac}
        {device.is_gateway && " · gateway"}
        {device.is_self && " · this host"}
      </div>
      {device.hops?.length > 0 && (
        <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 4 }}>
          Route: {device.hops.join(" → ")} → {device.ip}
        </div>
      )}

      <div style={{ display: "flex", gap: 10, marginTop: 16 }}>
        <StatTile label="Latency" value={device.latency_ms} unit="ms" />
        <StatTile label="Jitter" value={device.jitter_ms} unit="ms" />
        <StatTile label="Packet loss" value={device.packet_loss_pct} unit="%" />
      </div>

      <div style={{ marginTop: 20 }}>
        <LatencyChart history={device.history} />
      </div>
      <div style={{ marginTop: 16 }}>
        <LossChart history={device.history} />
      </div>
    </div>
  );
}
