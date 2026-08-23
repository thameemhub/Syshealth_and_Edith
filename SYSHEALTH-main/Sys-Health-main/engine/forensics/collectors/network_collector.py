"""
SysHealth+ v4.0 — Network Collector
Collects DNS RTT, ICMP ping latency, and network adapter statistics.
"""

import logging
import socket
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("SysHealth.Forensics.NetworkCollector")

__all__ = ["collect_network"]


def _measure_dns_rtt(hostname: str = "dns.google", port: int = 53,
                     timeout: float = 5.0) -> Optional[float]:
    """Measure DNS resolution round-trip time in milliseconds."""
    try:
        start = time.perf_counter()
        socket.setdefaulttimeout(timeout)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((hostname, port))
        rtt = (time.perf_counter() - start) * 1000
        sock.close()
        return round(rtt, 2)
    except Exception as exc:
        logger.warning("DNS RTT measurement failed: %s", exc)
        return None


def _measure_ping(host: str = "8.8.8.8", count: int = 3) -> Optional[Dict[str, Any]]:
    """Run ICMP ping and parse results."""
    try:
        if sys.platform == "win32":
            cmd = ["ping", "-n", str(count), "-w", "3000", host]
            run_kwargs = {"creationflags": 0x08000000}
        else:
            cmd = ["ping", "-c", str(count), "-W", "3", host]
            run_kwargs = {}

        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=20, **run_kwargs
        )

        if proc.returncode != 0:
            return {"reachable": False, "host": host, "error": "Host unreachable"}

        output = proc.stdout
        result: Dict[str, Any] = {"reachable": True, "host": host, "raw": output}

        # Parse latency from output
        if sys.platform == "win32":
            # Windows: Minimum = Xms, Maximum = Xms, Average = Xms
            for line in output.splitlines():
                line = line.strip()
                if "Average" in line or "average" in line:
                    import re
                    match = re.search(r'(\d+)ms', line.split("Average")[-1] if "Average" in line else line)
                    if match:
                        result["avg_ms"] = float(match.group(1))
                if "Minimum" in line:
                    import re
                    match = re.search(r'Minimum\s*=\s*(\d+)ms', line)
                    if match:
                        result["min_ms"] = float(match.group(1))
                if "Maximum" in line:
                    import re
                    match = re.search(r'Maximum\s*=\s*(\d+)ms', line)
                    if match:
                        result["max_ms"] = float(match.group(1))
                # Packets stats
                if "Lost" in line:
                    import re
                    lost_match = re.search(r'Lost\s*=\s*(\d+)', line)
                    if lost_match:
                        result["packets_lost"] = int(lost_match.group(1))
        else:
            # Linux/Mac: rtt min/avg/max/mdev
            for line in output.splitlines():
                if "rtt" in line or "round-trip" in line:
                    import re
                    match = re.search(r'([\d.]+)/([\d.]+)/([\d.]+)', line)
                    if match:
                        result["min_ms"] = float(match.group(1))
                        result["avg_ms"] = float(match.group(2))
                        result["max_ms"] = float(match.group(3))

        return result
    except subprocess.TimeoutExpired:
        return {"reachable": False, "host": host, "error": "Ping timed out"}
    except Exception as exc:
        logger.warning("Ping measurement failed: %s", exc)
        return None


def _get_adapter_stats() -> List[Dict[str, Any]]:
    """Get network adapter statistics via psutil and WMI."""
    adapters: List[Dict[str, Any]] = []

    try:
        import psutil
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        counters = psutil.net_io_counters(pernic=True)

        for name, st in stats.items():
            adapter: Dict[str, Any] = {
                "name": name,
                "is_up": st.isup,
                "speed_mbps": st.speed,
                "mtu": st.mtu,
                "duplex": str(st.duplex) if st.duplex else None,
            }

            # Addresses
            if name in addrs:
                for addr in addrs[name]:
                    if addr.family == socket.AF_INET:
                        adapter["ipv4"] = addr.address
                    elif addr.family == socket.AF_INET6:
                        adapter.setdefault("ipv6", addr.address)

            # Counters
            if name in counters:
                c = counters[name]
                adapter["bytes_sent"] = c.bytes_sent
                adapter["bytes_recv"] = c.bytes_recv
                adapter["packets_sent"] = c.packets_sent
                adapter["packets_recv"] = c.packets_recv
                adapter["errin"] = c.errin
                adapter["errout"] = c.errout
                adapter["dropin"] = c.dropin
                adapter["dropout"] = c.dropout

            adapters.append(adapter)
    except Exception as exc:
        logger.warning("Adapter stats collection failed: %s", exc)

    return adapters


def collect_network() -> Dict[str, Any]:
    """Collect network diagnostics including DNS RTT, ping, and adapter stats.

    Returns:
        Dictionary with dns_rtt_ms, ping_result, adapters, and connectivity status.
    """
    result: Dict[str, Any] = {
        "dns_rtt_ms": None,
        "ping": None,
        "adapters": [],
        "connectivity": "unknown",
    }

    # DNS RTT
    result["dns_rtt_ms"] = _measure_dns_rtt()

    # ICMP Ping
    result["ping"] = _measure_ping()

    # Adapter stats
    result["adapters"] = _get_adapter_stats()

    # Determine connectivity
    if result["ping"] and result["ping"].get("reachable"):
        result["connectivity"] = "online"
    elif result["dns_rtt_ms"] is not None:
        result["connectivity"] = "limited"
    else:
        result["connectivity"] = "offline"

    logger.info("Network collection completed: %s, %d adapters",
                result["connectivity"], len(result["adapters"]))
    return result
