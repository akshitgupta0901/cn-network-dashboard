![CI](https://github.com/akshitgupta0901/cn-network-dashboard/actions/workflows/ci.yml/badge.svg)

# Real-Time Network Topology & Health Dashboard

A live LAN topology and health monitor built as a Computer Networks course
project. A Python backend uses raw ARP requests to discover every device on
the local subnet, then continuously pings and traceroutes them to track
latency, jitter, and packet loss — streaming the live results to any number
of browser clients over a WebSocket. The React frontend renders the
discovered devices as an interactive topology graph and plots per-device
health history in real time. The project exists to demonstrate, hands-on,
how ARP resolves IP-to-MAC on a LAN, how ICMP Echo/traceroute expose
reachability and path information, and how a persistent client-server
channel (WebSocket) can push live network state to a UI without polling.

![demo](demo.gif)

## Architecture

```mermaid
flowchart LR
    subgraph Backend["Python Backend (FastAPI)"]
        D["discovery.py<br/>ARP sweep"] -->|"IP, MAC, hostname"| Store[("Shared in-memory<br/>device store<br/>state.py")]
        M["monitor.py<br/>ping + traceroute loop"] -->|"latency, jitter,<br/>loss, hops"| Store
        Store --> B["main.py<br/>WebSocket broadcast"]
    end

    B -->|"JSON snapshot, ~1x/sec"| WS(("/ws"))
    WS --> Frontend

    subgraph Frontend["React Frontend"]
        Hook["useDeviceFeed.js<br/>WS client"] --> Topo["Topology Graph<br/>(react-flow)"]
        Hook --> Charts["Latency / Loss Charts<br/>(recharts)"]
    end
```

Discovery and monitoring are independent background loops that both read
from and write to one shared, in-memory device store; the broadcast loop
just streams whatever is currently in that store. That decoupling is what
lets a newly-discovered device start appearing on the frontend, live,
without restarting anything — see `backend/app/discovery.py`,
`backend/app/monitor.py`, `backend/app/state.py`, and `backend/app/main.py`.

## Tech stack

| Layer | Tech |
|---|---|
| Device discovery | Python, [Scapy](https://scapy.net/) (raw ARP) |
| Health polling | Python, Scapy (raw ICMP Echo + TTL traceroute) |
| Backend server | [FastAPI](https://fastapi.tiangolo.com/), WebSocket |
| Frontend framework | React (Vite) |
| Topology visualization | [react-flow](https://reactflow.dev/) |
| Latency/health charts | [recharts](https://recharts.org/) |

## Project structure

```
backend/
  app/
    config.py      subnet/interval detection & tunables
    models.py       DeviceState, rolling history, status thresholds
    state.py        in-memory async-safe device registry
    discovery.py    ARP sweep (Scapy) + hostname resolution
    monitor.py      ICMP ping sweeps (latency/jitter/loss) + TTL traceroute
    main.py         FastAPI app, /ws WebSocket, REST endpoints
  requirements.txt
frontend/
  src/
    hooks/useDeviceFeed.js   WebSocket client with auto-reconnect
    components/              DeviceList, TopologyGraph, DeviceDetail, charts
    App.jsx
```

## Setup & installation

### Backend

Raw ARP frames and ICMP packets require raw-socket access, so **the backend
must run with elevated privileges** — root on macOS/Linux, Administrator on
Windows. This is a hard requirement of the OS networking stack, not a
project setting: without it, ARP scans and pings fail with permission
errors and no LAN devices beyond the local machine are ever discovered.

```bash
cd backend
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

sudo venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
# Windows: run the equivalent command from an Administrator shell
```

Tunables are environment variables (see `app/config.py`): `SUBNET_CIDR`,
`ARP_RESCAN_INTERVAL_SEC`, `PING_INTERVAL_SEC`, `TRACEROUTE_INTERVAL_SEC`,
`DEGRADED_LATENCY_MS`, `DEGRADED_LOSS_PCT`, `OFFLINE_CONSECUTIVE_MISSES`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open the printed local URL (default `http://localhost:5173`). It connects to
`ws://<host>:8000/ws` by default; override with `VITE_WS_URL` if the backend
runs elsewhere.

## How it works

- **Discovery**: `discovery.py` ARP-sweeps `SUBNET_CIDR` every
  `ARP_RESCAN_INTERVAL_SEC` seconds, resolving hostnames via reverse DNS and
  tagging the default gateway. The subnet is auto-detected from the host's
  **actual OS-reported netmask**, not assumed to be a /24 — see
  "Known limitations" below.
- **Health polling**: `monitor.py` sends one ICMP echo to every known device
  each `PING_INTERVAL_SEC`, recording RTT (or a loss) into a rolling history
  buffer per device. Status is derived from the recent window: `offline`
  after `OFFLINE_CONSECUTIVE_MISSES` consecutive drops, `degraded` above the
  latency/loss thresholds, otherwise `online`.
- **Topology**: a lightweight TTL-incrementing traceroute runs periodically
  per device to record intermediate router hops; the frontend renders a star
  topology centered on the gateway (or the local host if no gateway is
  found).
- **Live updates**: `main.py` broadcasts a full device snapshot to every
  connected WebSocket client once per second. The device list/topology
  default to showing only devices that have replied to at least one ping,
  since a large subnet can ARP-discover far more hosts than ever respond to
  ICMP; a toggle in the UI reveals the full, unfiltered list.

## Known limitations

- **Same-LAN only.** ARP discovery works at Layer 2, so it only sees devices
  on the same local Ethernet/Wi-Fi segment as the host running the backend.
  There is no cross-subnet or routed-network discovery — that's what ARP
  fundamentally cannot do (routers don't forward ARP broadcasts).
- **Client isolation on enterprise/campus Wi-Fi.** Many managed networks
  deliberately block device-to-device traffic (ARP and/or ICMP) between
  clients as a security policy, even though every device is genuinely
  connected to the same access point/subnet. On such networks, expect ARP
  replies and/or pings to silently fail for other clients — that's the
  network enforcing policy, not a bug in this project.
- **iPhones (and some other devices) don't answer ICMP by default.** iOS
  blocks incoming ping requests out of the box, so an iPhone can be fully
  connected and show up via ARP, yet never register a successful ping — it
  will appear as "unresponsive" and stay hidden in the default filtered
  view (visible via "Show all discovered devices").
- **Subnet size is read from the OS, not assumed.** Early versions of this
  project assumed a /24 around the host's IP, which is wrong on any network
  that isn't actually a /24 — campus and enterprise Wi-Fi commonly hand out
  /21 or /22 blocks. The backend now reads the real interface netmask
  (`app/config.py: _detect_subnet`) so the ARP sweep matches the actual
  broadcast domain; a /24 guess is only used as a last-resort fallback if
  the OS netmask can't be read.
