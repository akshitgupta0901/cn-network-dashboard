import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Deque, Optional

from app import config


class Status(str, Enum):
    ONLINE = "online"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    UNKNOWN = "unknown"


@dataclass
class Sample:
    timestamp: float
    latency_ms: Optional[float]  # None means the probe was lost


@dataclass
class DeviceState:
    ip: str
    mac: str
    hostname: Optional[str] = None
    is_gateway: bool = False
    is_self: bool = False
    status: Status = Status.UNKNOWN
    last_seen: Optional[float] = None
    hops: list[str] = field(default_factory=list)  # intermediate router IPs to this device

    history: Deque[Sample] = field(
        default_factory=lambda: deque(maxlen=config.HISTORY_LENGTH)
    )
    consecutive_misses: int = 0

    def record_sample(self, latency_ms: Optional[float]) -> None:
        now = time.time()
        self.history.append(Sample(timestamp=now, latency_ms=latency_ms))
        if latency_ms is not None:
            self.last_seen = now
            self.consecutive_misses = 0
        else:
            self.consecutive_misses += 1
        self._recompute_status()

    def _recompute_status(self) -> None:
        if self.consecutive_misses >= config.OFFLINE_CONSECUTIVE_MISSES:
            self.status = Status.OFFLINE
            return

        recent = list(self.history)[-20:]
        if not recent:
            self.status = Status.UNKNOWN
            return

        lost = sum(1 for s in recent if s.latency_ms is None)
        loss_pct = 100.0 * lost / len(recent)
        latencies = [s.latency_ms for s in recent if s.latency_ms is not None]
        avg_latency = sum(latencies) / len(latencies) if latencies else None

        if avg_latency is None:
            self.status = Status.OFFLINE
        elif loss_pct >= config.DEGRADED_LOSS_PCT or avg_latency >= config.DEGRADED_LATENCY_MS:
            self.status = Status.DEGRADED
        else:
            self.status = Status.ONLINE

    def metrics(self) -> dict:
        recent = list(self.history)[-20:]
        latencies = [s.latency_ms for s in recent if s.latency_ms is not None]
        loss_pct = 100.0 * (len(recent) - len(latencies)) / len(recent) if recent else 0.0

        jitter_ms = None
        if len(latencies) >= 2:
            diffs = [abs(latencies[i] - latencies[i - 1]) for i in range(1, len(latencies))]
            jitter_ms = sum(diffs) / len(diffs)

        current_latency = latencies[-1] if latencies else None

        return {
            "latency_ms": round(current_latency, 2) if current_latency is not None else None,
            "jitter_ms": round(jitter_ms, 2) if jitter_ms is not None else None,
            "packet_loss_pct": round(loss_pct, 1),
        }

    def to_dict(self) -> dict:
        m = self.metrics()
        return {
            "ip": self.ip,
            "mac": self.mac,
            "hostname": self.hostname,
            "is_gateway": self.is_gateway,
            "is_self": self.is_self,
            "status": self.status.value,
            "last_seen": self.last_seen,
            "hops": self.hops,
            "latency_ms": m["latency_ms"],
            "jitter_ms": m["jitter_ms"],
            "packet_loss_pct": m["packet_loss_pct"],
            "history": [
                {"t": s.timestamp, "latency_ms": s.latency_ms}
                for s in list(self.history)[-config.HISTORY_LENGTH :]
            ],
        }
