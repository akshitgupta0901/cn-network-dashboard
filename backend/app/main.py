import asyncio
import contextlib
import logging
import traceback

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.discovery import arp_scan_once, discovery_loop, _get_default_gateway, _resolve_hostname
from app.monitor import ping_loop, traceroute_loop
from app.state import store

logger = logging.getLogger("network_dashboard")

app = FastAPI(title="Network Topology & Health Dashboard")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_ws_clients: set[WebSocket] = set()


async def _supervised(name: str, coro) -> None:
    """Run a background loop, logging a full traceback if it ever dies
    instead of failing silently (e.g. missing raw-socket privileges)."""
    try:
        await coro
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001
        logger.error("[%s] background task crashed:\n%s", name, traceback.format_exc())


@app.on_event("startup")
async def startup() -> None:
    logger.info("Starting background tasks (subnet=%s, local_ip=%s)", config.SUBNET_CIDR, config.LOCAL_IP)
    app.state.tasks = [
        asyncio.create_task(_supervised("discovery_loop", discovery_loop())),
        asyncio.create_task(_supervised("ping_loop", ping_loop())),
        asyncio.create_task(_supervised("traceroute_loop", traceroute_loop())),
        asyncio.create_task(_supervised("broadcast_loop", broadcast_loop())),
    ]


@app.on_event("shutdown")
async def shutdown() -> None:
    for task in app.state.tasks:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


async def broadcast_loop() -> None:
    while True:
        await asyncio.sleep(config.BROADCAST_INTERVAL_SEC)
        if not _ws_clients:
            continue
        payload = {
            "type": "snapshot",
            "subnet": config.SUBNET_CIDR,
            "local_ip": config.LOCAL_IP,
            "devices": await store.snapshot(),
        }
        dead = set()
        for ws in _ws_clients:
            try:
                await ws.send_json(payload)
            except Exception:  # noqa: BLE001
                dead.add(ws)
        _ws_clients.difference_update(dead)


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    _ws_clients.add(websocket)
    try:
        payload = {
            "type": "snapshot",
            "subnet": config.SUBNET_CIDR,
            "local_ip": config.LOCAL_IP,
            "devices": await store.snapshot(),
        }
        await websocket.send_json(payload)
        while True:
            # Keep the connection alive; clients don't need to send anything,
            # but we read to detect disconnects.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        _ws_clients.discard(websocket)


@app.get("/api/devices")
async def get_devices():
    return {
        "subnet": config.SUBNET_CIDR,
        "local_ip": config.LOCAL_IP,
        "devices": await store.snapshot(),
    }


@app.post("/api/rescan")
async def rescan():
    gateway_ip = _get_default_gateway()
    devices = await arp_scan_once()
    for ip, mac in devices:
        hostname = await asyncio.to_thread(_resolve_hostname, ip)
        await store.upsert(
            ip, mac, hostname=hostname,
            is_gateway=(ip == gateway_ip),
            is_self=(ip == config.LOCAL_IP),
        )
    return {"discovered": len(devices)}


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host=config.WS_HOST, port=config.WS_PORT)
