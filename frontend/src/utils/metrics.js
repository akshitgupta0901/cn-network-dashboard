export function toChartTime(history) {
  return history.map((s) => ({
    time: new Date(s.t * 1000),
    label: new Date(s.t * 1000).toLocaleTimeString([], {
      minute: "2-digit",
      second: "2-digit",
    }),
    latency_ms: s.latency_ms,
  }));
}

export function rollingLoss(history, window = 10) {
  return history.map((_, i) => {
    const start = Math.max(0, i - window + 1);
    const slice = history.slice(start, i + 1);
    const lost = slice.filter((s) => s.latency_ms == null).length;
    const pct = (100 * lost) / slice.length;
    return {
      time: new Date(history[i].t * 1000),
      label: new Date(history[i].t * 1000).toLocaleTimeString([], {
        minute: "2-digit",
        second: "2-digit",
      }),
      loss_pct: Math.round(pct * 10) / 10,
    };
  });
}
