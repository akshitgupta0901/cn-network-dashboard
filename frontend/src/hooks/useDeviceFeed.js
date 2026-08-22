import { useEffect, useRef, useState } from "react";

const WS_URL =
  import.meta.env.VITE_WS_URL ??
  `ws://${window.location.hostname}:8000/ws`;

const RECONNECT_DELAY_MS = 2000;

export function useDeviceFeed() {
  const [devices, setDevices] = useState([]);
  const [meta, setMeta] = useState({ subnet: null, localIp: null });
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    let cancelled = false;

    function connect() {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!cancelled) setConnected(true);
      };

      ws.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        if (payload.type === "snapshot") {
          setDevices(payload.devices);
          setMeta({ subnet: payload.subnet, localIp: payload.local_ip });
        }
      };

      ws.onclose = () => {
        if (cancelled) return;
        setConnected(false);
        timerRef.current = setTimeout(connect, RECONNECT_DELAY_MS);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();

    return () => {
      cancelled = true;
      clearTimeout(timerRef.current);
      wsRef.current?.close();
    };
  }, []);

  return { devices, meta, connected };
}
