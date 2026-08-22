import { useMemo } from "react";
import ReactFlow, { Background, Controls, MarkerType } from "reactflow";
import "reactflow/dist/style.css";

const STATUS_COLOR = {
  online: "var(--status-good)",
  degraded: "var(--status-warning)",
  offline: "var(--status-critical)",
  unknown: "var(--status-unknown)",
};

function nodeStyle(status, isCenter) {
  return {
    border: `2px solid ${STATUS_COLOR[status] ?? STATUS_COLOR.unknown}`,
    borderRadius: 10,
    padding: "8px 12px",
    background: "var(--surface-1)",
    color: "var(--text-primary)",
    fontSize: 12,
    fontWeight: isCenter ? 700 : 500,
    minWidth: 120,
    textAlign: "center",
    whiteSpace: "pre-line",
  };
}

export default function TopologyGraph({ devices, selectedIp, onSelect }) {
  const { nodes, edges } = useMemo(() => {
    const gateway = devices.find((d) => d.is_gateway);
    const self = devices.find((d) => d.is_self);
    const center = gateway ?? self;
    const others = devices.filter((d) => d.ip !== center?.ip);

    const nodes = [];
    const edges = [];

    if (center) {
      nodes.push({
        id: center.ip,
        position: { x: 0, y: 0 },
        data: { label: `${center.hostname || center.ip}\n${center.ip}` },
        style: nodeStyle(center.status, true),
      });
    }

    const radius = Math.max(220, others.length * 26);
    others.forEach((d, i) => {
      const angle = (2 * Math.PI * i) / Math.max(others.length, 1);
      const x = radius * Math.cos(angle);
      const y = radius * Math.sin(angle);
      nodes.push({
        id: d.ip,
        position: { x, y },
        data: { label: `${d.hostname || d.ip}\n${d.ip}` },
        style: nodeStyle(d.status, false),
      });

      if (center) {
        edges.push({
          id: `${center.ip}-${d.ip}`,
          source: center.ip,
          target: d.ip,
          animated: d.status === "online",
          style: { stroke: STATUS_COLOR[d.status] ?? STATUS_COLOR.unknown },
          markerEnd: { type: MarkerType.ArrowClosed },
        });
      }
    });

    return { nodes, edges };
  }, [devices]);

  const styledNodes = nodes.map((n) => ({
    ...n,
    style: {
      ...n.style,
      outline: n.id === selectedIp ? "2px solid var(--series-1)" : "none",
      outlineOffset: 2,
    },
  }));

  return (
    <ReactFlow
      nodes={styledNodes}
      edges={edges}
      onNodeClick={(_, node) => onSelect(node.id)}
      fitView
      proOptions={{ hideAttribution: true }}
    >
      <Background color="var(--gridline)" gap={24} />
      <Controls />
    </ReactFlow>
  );
}
