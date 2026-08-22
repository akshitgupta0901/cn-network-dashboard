import ipaddress
import os
import platform
import re
import socket
import struct
import subprocess


def _detect_local_ip() -> str:
    """Find this host's own LAN-facing IPv4 address.

    Opens a UDP socket "connected" to a public address (8.8.8.8) - no
    packet is actually sent for UDP connect(), it just asks the OS to pick
    which local interface/IP would be used to reach that destination, and
    that's what we read back. This is a standard trick for finding "my own
    IP" without hardcoding an interface name.

    Returns:
        The detected IPv4 address, or ``"127.0.0.1"`` if nothing is
        reachable (e.g. no network connection).
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _detect_netmask(local_ip: str) -> str | None:
    """Look up the real netmask the OS has assigned to the interface
    holding ``local_ip``, by parsing ``ifconfig`` (macOS) or ``ip addr``
    (Linux) output.

    Args:
        local_ip: The address to search for among the host's interfaces
            (normally the value returned by ``_detect_local_ip``).

    Returns:
        The netmask as a dotted-quad string (macOS, e.g. ``"255.255.248.0"``)
        or a CIDR prefix length string (Linux, e.g. ``"21"``) - both forms
        are accepted by ``ipaddress.ip_network``. Returns ``None`` if the
        interface can't be found or the platform isn't macOS/Linux, in
        which case the caller falls back to a /24 guess.
    """
    try:
        system = platform.system()
        if system == "Darwin":
            out = subprocess.run(["ifconfig"], capture_output=True, text=True, timeout=3).stdout
            # Interface stanzas are delimited by unindented header lines
            # ("en0: flags=..."), not blank lines - split on those.
            for block in re.split(r"(?=^\S)", out, flags=re.MULTILINE):
                if f"inet {local_ip} " in block:
                    m = re.search(r"netmask (0x[0-9a-fA-F]+)", block)
                    if m:
                        mask_int = int(m.group(1), 16)
                        return socket.inet_ntoa(struct.pack("!I", mask_int))
        elif system == "Linux":
            out = subprocess.run(
                ["ip", "-o", "-f", "inet", "addr", "show"], capture_output=True, text=True, timeout=3
            ).stdout
            m = re.search(rf"inet {re.escape(local_ip)}/(\d+)", out)
            if m:
                return m.group(1)
    except Exception:
        pass
    return None


def _detect_subnet() -> str:
    """Compute the CIDR range the ARP scan should sweep.

    Reads the OS-reported netmask (via ``_detect_netmask``) instead of
    just assuming a /24 (256 addresses) around the local IP, because
    that assumption is only correct on small/home networks. Campus,
    enterprise, and office Wi-Fi commonly hand out larger blocks - a /21
    (2048 addresses) or /22 - and a /24 guess on one of those networks
    silently scans a small slice of the real segment: it can miss the
    default gateway entirely and most other devices, while Scapy logs
    "MAC address to reach destination not found, using broadcast" for
    every address the guess got wrong. Reading the actual interface
    netmask makes the scan match the real Layer-2 broadcast domain
    regardless of network size.

    Returns:
        A CIDR string, e.g. ``"172.16.32.0/21"``. Precedence: the
        ``SUBNET_CIDR`` environment variable if set (manual override),
        otherwise the OS-derived netmask, otherwise a /24 guess as a last
        resort if the netmask can't be read.
    """
    env_subnet = os.environ.get("SUBNET_CIDR")
    if env_subnet:
        return env_subnet

    local_ip = _detect_local_ip()
    mask = _detect_netmask(local_ip)
    if mask:
        return str(ipaddress.ip_network(f"{local_ip}/{mask}", strict=False))

    return str(ipaddress.ip_network(f"{local_ip}/24", strict=False))


LOCAL_IP = _detect_local_ip()
SUBNET_CIDR = _detect_subnet()

# Polling / discovery cadence
ARP_RESCAN_INTERVAL_SEC = int(os.environ.get("ARP_RESCAN_INTERVAL_SEC", 20))
PING_INTERVAL_SEC = float(os.environ.get("PING_INTERVAL_SEC", 2))
TRACEROUTE_INTERVAL_SEC = int(os.environ.get("TRACEROUTE_INTERVAL_SEC", 30))
BROADCAST_INTERVAL_SEC = float(os.environ.get("BROADCAST_INTERVAL_SEC", 1))

# Rolling history window (number of samples kept per device)
HISTORY_LENGTH = int(os.environ.get("HISTORY_LENGTH", 90))

# Status thresholds
DEGRADED_LATENCY_MS = float(os.environ.get("DEGRADED_LATENCY_MS", 150))
DEGRADED_LOSS_PCT = float(os.environ.get("DEGRADED_LOSS_PCT", 10))
OFFLINE_CONSECUTIVE_MISSES = int(os.environ.get("OFFLINE_CONSECUTIVE_MISSES", 3))

# Ping behaviour
PING_TIMEOUT_SEC = float(os.environ.get("PING_TIMEOUT_SEC", 1))

WS_HOST = os.environ.get("WS_HOST", "0.0.0.0")
WS_PORT = int(os.environ.get("WS_PORT", 8000))
