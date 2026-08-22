"""Continuous ping polling (latency/jitter/loss) and periodic traceroute
to derive per-device network hops, using Scapy raw ICMP packets.
"""
import asyncio
import time

from scapy.all import ICMP, IP, sr

from app import config
from app.state import store

# Raw sockets are not safely shared across concurrent scapy calls; serialize them.
_scapy_lock = asyncio.Lock()


def _ping_sweep_sync(ips: list[str], timeout: float) -> dict[str, float | None]:
    """Send one ICMP Echo Request to each address in a single batch and
    collect the round-trip times.

    This is the core latency measurement: Scapy's ``sr()`` (send/receive)
    transmits one ``IP()/ICMP()`` packet per destination back-to-back, then
    listens until ``timeout`` seconds have passed, matching each reply to
    the request that triggered it. Sending as one batch (rather than one
    ping-and-wait per host) is what lets this project poll every discovered
    device every couple of seconds without the sweep time growing linearly
    with the number of devices.

    Args:
        ips: Destination IPv4 addresses to ping, one echo request each.
        timeout: Seconds to wait for replies after the whole batch is sent.

    Returns:
        A dict mapping every input IP to its round-trip time in
        milliseconds, or ``None`` if no Echo Reply was received before the
        timeout (i.e. that probe counts as a lost packet).
    """
    if not ips:
        return {}

    packets = [IP(dst=ip) / ICMP() for ip in ips]
    answered, _unanswered = sr(packets, timeout=timeout, verbose=False)

    results: dict[str, float | None] = {ip: None for ip in ips}
    for sent, received in answered:
        rtt_ms = (received.time - sent.sent_time) * 1000.0
        results[sent.dst] = rtt_ms
    return results


async def ping_loop() -> None:
    """Continuously ping every known device and feed the results into its
    rolling history.

    Runs forever as a background asyncio task. Each iteration: reads the
    current device list from the shared store (so newly ARP-discovered
    devices are picked up automatically, without restarting anything),
    pings all of them in one batch via ``_ping_sweep_sync``, and records
    each result (a latency in ms, or a loss) onto the matching
    ``DeviceState`` - which is what drives the online/degraded/offline
    status and the latency/jitter/loss numbers shown in the UI. The loop
    self-paces to roughly ``config.PING_INTERVAL_SEC`` between sweeps by
    subtracting however long the sweep itself took.
    """
    while True:
        start = time.time()
        try:
            ips = await store.all_ips()
            async with _scapy_lock:
                results = await asyncio.to_thread(_ping_sweep_sync, ips, config.PING_TIMEOUT_SEC)

            for ip, rtt_ms in results.items():
                device = await store.get(ip)
                if device:
                    device.record_sample(rtt_ms)
        except Exception as exc:  # noqa: BLE001
            print(f"[monitor] ping sweep error: {exc}")

        elapsed = time.time() - start
        await asyncio.sleep(max(0.0, config.PING_INTERVAL_SEC - elapsed))


def _traceroute_sync(ip: str, max_hops: int = 6, timeout: float = 1.0) -> list[str]:
    """Run a minimal traceroute to ``ip`` using the classic TTL-increment
    technique, and return the routers seen along the way.

    Sends one ICMP Echo Request per TTL value, starting at 1: a packet with
    TTL=1 is decremented to 0 and dropped by the *first* router on the
    path, which replies with an ICMP "Time Exceeded" message revealing its
    own address; TTL=2 reaches the second router, and so on, until either
    the destination itself finally replies (a normal Echo Reply) or
    ``max_hops`` is reached without getting there. This is the same
    principle the Unix/Windows ``traceroute``/``tracert`` tools use.

    Args:
        ip: Destination IPv4 address to trace the route to.
        max_hops: Highest TTL to try before giving up on reaching ``ip``.
        timeout: Seconds to wait for a reply at each TTL before moving on
            (that hop is simply skipped, e.g. a router that filters ICMP).

    Returns:
        The IP addresses that replied, in path order from the first hop
        onward. The last entry is ``ip`` itself if it was actually reached
        within ``max_hops``; callers that only want the intermediate
        routers filter that final entry out.
    """
    hops: list[str] = []
    for ttl in range(1, max_hops + 1):
        packet = IP(dst=ip, ttl=ttl) / ICMP()
        answered, _ = sr([packet], timeout=timeout, verbose=False)
        if not answered:
            continue
        _sent, received = answered[0]
        hops.append(received.src)
        if received.src == ip:
            break
    return hops


async def traceroute_loop() -> None:
    """Periodically re-trace the route to every known device and store the
    intermediate hops for the topology view.

    Runs forever as a background asyncio task, re-reading the device list
    from the shared store each cycle (same reasoning as ``ping_loop``: new
    devices are included automatically). The local host itself is skipped
    (there is no route "to yourself"). Traceroute is far slower than a
    ping sweep - up to ``max_hops`` sequential probes per device - so it
    runs on its own, much longer, interval (``config.TRACEROUTE_INTERVAL_SEC``)
    separate from the ping loop's fast cadence.
    """
    while True:
        try:
            ips = await store.all_ips()
            for ip in ips:
                device = await store.get(ip)
                if device is None or device.is_self:
                    continue
                async with _scapy_lock:
                    hops = await asyncio.to_thread(_traceroute_sync, ip)
                # drop the final hop (the device itself), keep only intermediates
                device.hops = [h for h in hops if h != ip]
        except Exception as exc:  # noqa: BLE001
            print(f"[monitor] traceroute error: {exc}")

        await asyncio.sleep(config.TRACEROUTE_INTERVAL_SEC)
