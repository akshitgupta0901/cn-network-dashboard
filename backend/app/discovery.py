"""ARP-based LAN device discovery using Scapy.

Requires elevated privileges (root / CAP_NET_RAW) to send raw ARP frames.
"""
import asyncio
import socket

from scapy.all import ARP, Ether, conf, srp

from app import config
from app.state import store


def _get_default_gateway() -> str | None:
    """Find the router this host would use to reach the internet, by
    reading the OS's own routing table through Scapy.

    Looks for the "default route" entry - the one matching destination
    network 0.0.0.0/0 (i.e. "anything not covered by a more specific
    route") - and returns its gateway address. This is the same entry
    ``ip route`` / ``netstat -rn`` label as ``default`` or ``0.0.0.0``.
    It's used purely to flag one discovered device as "the gateway" so the
    topology view can center the star layout on it.

    Returns:
        The gateway's IPv4 address, or ``None`` if no default route is
        configured or the routing table can't be read.
    """
    try:
        gws = conf.route.routes
        for net, mask, gw, iface, addr, metric in gws:
            if net == 0 and mask == 0 and gw not in ("0.0.0.0", ""):
                return gw
    except Exception:
        pass
    return None


def _resolve_hostname(ip: str) -> str | None:
    """Reverse-resolve an IP address to a hostname via DNS/mDNS, best-effort.

    Wraps ``socket.gethostbyaddr``, which performs a PTR/reverse lookup
    (and, on most OSes, also tries mDNS for ``.local`` names, which is how
    e.g. phones and laptops on the same LAN are commonly named). Devices
    with no reverse record (many IoT/embedded devices, or routers with no
    PTR entry) simply show their IP address in the UI instead.

    Args:
        ip: IPv4 address to look up.

    Returns:
        The resolved hostname, or ``None`` if the lookup fails for any
        reason (no PTR record, DNS timeout, etc.).
    """
    try:
        return socket.gethostbyaddr(ip)[0]
    except (socket.herror, socket.gaierror, OSError):
        return None


def _arp_scan_sync(subnet_cidr: str) -> list[tuple[str, str]]:
    """Sweep a subnet with ARP requests to find every live device on the
    local Ethernet segment.

    Builds one Ethernet frame per possible host in ``subnet_cidr``,
    addressed to the broadcast MAC (``ff:ff:ff:ff:ff:ff``) and carrying an
    ARP "who-has" request. Every device on the LAN receives every request
    (that's what a broadcast is) but only the device that actually owns the
    target IP sends back an ARP reply containing its real MAC address -
    which is exactly the (IP, MAC) discovery this project needs, and it
    works whether or not the target host even responds to ICMP later.
    Blocking/synchronous by design; call via ``arp_scan_once()`` from async
    code so it doesn't stall the event loop.

    Args:
        subnet_cidr: The subnet to sweep, e.g. ``"192.168.1.0/24"``.

    Returns:
        A list of ``(ip, mac)`` pairs, one per device that answered.
    """
    ether = Ether(dst="ff:ff:ff:ff:ff:ff")
    arp = ARP(pdst=subnet_cidr)
    packet = ether / arp

    answered, _ = srp(packet, timeout=3, retry=1, verbose=False)
    results = []
    for _sent, received in answered:
        results.append((received.psrc, received.hwsrc))
    return results


async def arp_scan_once() -> list[tuple[str, str]]:
    """Run one ARP sweep of the configured subnet without blocking the
    asyncio event loop.

    Scapy's packet I/O is synchronous, so the actual sweep (``_arp_scan_sync``)
    runs in a worker thread via ``asyncio.to_thread`` while the rest of the
    server keeps handling WebSocket clients and other background tasks.

    Returns:
        A list of ``(ip, mac)`` pairs for every device that answered, as
        returned by ``_arp_scan_sync``.
    """
    return await asyncio.to_thread(_arp_scan_sync, config.SUBNET_CIDR)


async def discovery_loop() -> None:
    """Register the local host, then re-scan the LAN for devices forever.

    Runs once as a background asyncio task for the lifetime of the server.
    First adds this machine itself to the device store (so it always shows
    up even before any ARP replies come in), then loops: ARP-sweep the
    subnet, upsert every device found (new IPs are added, already-known
    IPs just get their MAC/hostname refreshed - see ``DeviceStore.upsert``,
    which never resets an existing device's ping history), log any newly
    joined devices, and sleep for ``config.ARP_RESCAN_INTERVAL_SEC`` before
    repeating. Because ``ping_loop`` and ``traceroute_loop`` both re-read
    the device list from the shared store on every cycle, a device found
    here is picked up for monitoring within a few seconds without needing
    a restart.
    """
    gateway_ip = _get_default_gateway()
    local_ip = config.LOCAL_IP

    local_mac = conf.iface.mac if hasattr(conf.iface, "mac") else "00:00:00:00:00:00"
    await store.upsert(local_ip, local_mac, hostname=socket.gethostname(), is_self=True)

    while True:
        try:
            known_ips = set(await store.all_ips())
            devices = await arp_scan_once()
            newly_joined = []
            for ip, mac in devices:
                hostname = await asyncio.to_thread(_resolve_hostname, ip)
                await store.upsert(
                    ip,
                    mac,
                    hostname=hostname,
                    is_gateway=(ip == gateway_ip),
                    is_self=(ip == local_ip),
                )
                if ip not in known_ips:
                    newly_joined.append(ip)

            if newly_joined:
                print(f"[discovery] new device(s) joined the network: {', '.join(newly_joined)}")
        except PermissionError:
            print(
                "[discovery] ARP scan requires elevated privileges. "
                "Re-run the backend with sudo / administrator rights."
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[discovery] scan error: {exc}")

        await asyncio.sleep(config.ARP_RESCAN_INTERVAL_SEC)
