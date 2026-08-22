import { useState } from "react";
import { useDeviceFeed } from "./hooks/useDeviceFeed";
import DeviceList from "./components/DeviceList";
import TopologyGraph from "./components/TopologyGraph";
import DeviceDetail from "./components/DeviceDetail";

// The backend ARP-scans the whole local subnet, and on anything bigger than
// a home /24 (a campus/office /21 or /22, for example) that can mean
// hundreds of IPs that answer ARP but never once reply to a ping - dead
// leases, powered-off hosts, devices behind client isolation, etc. Showing
// all of them by default would bury the handful of devices anyone actually
// cares about. So the UI defaults to a filtered view: only devices that
// have replied to at least one ping since being discovered (device.last_seen
// is only ever set on a successful ping - see DeviceState.record_sample in
// backend/app/models.py). This is purely a display filter - the "Show all
// discovered devices" toggle below reveals the rest, and discovery/monitoring
// keep tracking every device either way, filtered or not.
function hasResponded(device) {
  return device.last_seen != null;
}

export default function App() {
  const { devices, meta, connected } = useDeviceFeed();
  const [selectedIp, setSelectedIp] = useState(null);
  const [showAll, setShowAll] = useState(false);

  const selectedDevice = devices.find((d) => d.ip === selectedIp) ?? null;

  const respondingDevices = devices.filter(hasResponded);
  const visibleDevices = showAll ? devices : respondingDevices;
  const hiddenCount = devices.length - respondingDevices.length;

  const counts = visibleDevices.reduce(
    (acc, d) => {
      acc[d.status] = (acc[d.status] ?? 0) + 1;
      return acc;
    },
    { online: 0, degraded: 0, offline: 0 }
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh" }}>
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "10px 20px",
          borderBottom: "1px solid var(--border)",
          background: "var(--surface-1)",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: 16 }}>Network Topology &amp; Health Dashboard</h1>
          <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
            {meta.subnet ?? "detecting subnet…"} · {visibleDevices.length} devices
            {!showAll && hiddenCount > 0 && ` (${hiddenCount} unresponsive hidden)`}
            {"  ·  "}
            <span style={{ color: "var(--status-good)" }}>{counts.online} online</span>
            {"  "}
            <span style={{ color: "var(--status-warning)" }}>{counts.degraded} degraded</span>
            {"  "}
            <span style={{ color: "var(--status-critical)" }}>{counts.offline} offline</span>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <button
            onClick={() => setShowAll((v) => !v)}
            style={{
              fontSize: 12,
              padding: "5px 10px",
              borderRadius: 6,
              border: "1px solid var(--border)",
              background: showAll ? "var(--surface-2)" : "var(--surface-1)",
              color: "var(--text-primary)",
              cursor: "pointer",
            }}
            title={
              showAll
                ? "Showing every ARP-discovered device, including ones that never answered a ping"
                : "Showing only devices that have answered at least one ping"
            }
          >
            {showAll
              ? "Show only responding devices"
              : `Show all discovered devices${hiddenCount > 0 ? ` (${hiddenCount})` : ""}`}
          </button>
          <div style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                background: connected ? "var(--status-good)" : "var(--status-critical)",
                display: "inline-block",
              }}
            />
            {connected ? "Live" : "Reconnecting…"}
          </div>
        </div>
      </header>

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "280px 1fr 360px", minHeight: 0 }}>
        <aside style={{ borderRight: "1px solid var(--border)", minHeight: 0 }}>
          <DeviceList devices={visibleDevices} selectedIp={selectedIp} onSelect={setSelectedIp} />
        </aside>

        <main style={{ minHeight: 0 }}>
          <TopologyGraph devices={visibleDevices} selectedIp={selectedIp} onSelect={setSelectedIp} />
        </main>

        <aside style={{ borderLeft: "1px solid var(--border)", minHeight: 0 }}>
          <DeviceDetail device={selectedDevice} />
        </aside>
      </div>
    </div>
  );
}
