import asyncio

from app.models import DeviceState


class DeviceStore:
    """Thread/async-safe in-memory registry of discovered devices."""

    def __init__(self) -> None:
        self._devices: dict[str, DeviceState] = {}
        self._lock = asyncio.Lock()

    async def upsert(self, ip: str, mac: str, hostname: str | None = None,
                      is_gateway: bool = False, is_self: bool = False) -> DeviceState:
        async with self._lock:
            device = self._devices.get(ip)
            if device is None:
                device = DeviceState(ip=ip, mac=mac, hostname=hostname,
                                      is_gateway=is_gateway, is_self=is_self)
                self._devices[ip] = device
            else:
                device.mac = mac or device.mac
                if hostname:
                    device.hostname = hostname
                device.is_gateway = device.is_gateway or is_gateway
                device.is_self = device.is_self or is_self
            return device

    async def get(self, ip: str) -> DeviceState | None:
        async with self._lock:
            return self._devices.get(ip)

    async def all_ips(self) -> list[str]:
        async with self._lock:
            return list(self._devices.keys())

    async def snapshot(self) -> list[dict]:
        async with self._lock:
            return [d.to_dict() for d in self._devices.values()]


store = DeviceStore()
