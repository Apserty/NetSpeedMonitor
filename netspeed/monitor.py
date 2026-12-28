"""Real-time network monitoring engine using psutil and Windows adapter metadata."""

from __future__ import annotations

import socket
import time
from collections import deque
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class AdapterInfo:
    name: str
    adapter_type: str  # "Wi-Fi", "Ethernet", "VPN", "Other"
    is_up: bool
    speed_mbps: int
    ipv4: str
    ipv6: str


@dataclass(frozen=True)
class NetworkSnapshot:
    timestamp: float
    adapter_name: str
    download_bps: float
    upload_bps: float
    peak_download_bps: float
    peak_upload_bps: float
    delta_rx_bytes: int
    delta_tx_bytes: int
    is_connected: bool
    active_adapter: AdapterInfo | None
    adapters: list[AdapterInfo]


def classify_adapter(name: str) -> str:
    """Classify a network adapter name as Wi-Fi, Ethernet, VPN, Loopback, or Other."""
    lower = name.lower()
    if "loopback" in lower or lower == "lo":
        return "Loopback"
    if any(k in lower for k in ("wi-fi", "wifi", "wlan", "wireless", "802.11")):
        return "Wi-Fi"
    if any(k in lower for k in ("vpn", "wireguard", "openvpn", "tap-", "tun", "tailscale", "zerotier")):
        return "VPN"
    if any(k in lower for k in ("ethernet", "eth", "lan", "realtek", "intel(r)", "gigabit", "pcie")):
        return "Ethernet"
    if any(k in lower for k in ("vethernet", "vmware", "virtualbox", "hyper-v", "wsl")):
        return "Virtual"
    return "Other"


def _is_ignored_adapter(name: str) -> bool:
    lower = name.lower()
    return "loopback" in lower or lower == "lo"


class NetworkMonitor:
    """Stateful network throughput calculator with rolling history and sleep/wake resilience."""

    MAX_HISTORY_SECONDS = 3600  # Keep up to 1 hour of 1s-resolution samples

    def __init__(self) -> None:
        self._selected_adapter: str = "All Adapters"
        self._paused: bool = False
        self._last_counters: dict[str, tuple[int, int]] = {}
        self._last_time: float | None = None
        self._peak_download_bps: float = 0.0
        self._peak_upload_bps: float = 0.0

        # Rolling history of (unix_timestamp, download_bps, upload_bps)
        self._history: deque[tuple[float, float, float]] = deque(maxlen=self.MAX_HISTORY_SECONDS)
        self._initialize_counters()

    def _initialize_counters(self) -> None:
        try:
            counters = psutil.net_io_counters(pernic=True) or {}
        except Exception:
            counters = {}
        self._last_counters = {
            name: (c.bytes_recv, c.bytes_sent)
            for name, c in counters.items()
            if not _is_ignored_adapter(name)
        }
        self._last_time = time.monotonic()

    def set_selected_adapter(self, adapter_name: str) -> None:
        if adapter_name != self._selected_adapter:
            self._selected_adapter = adapter_name
            self._peak_download_bps = 0.0
            self._peak_upload_bps = 0.0
            self._initialize_counters()

    def get_selected_adapter(self) -> str:
        return self._selected_adapter

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        if not paused:
            # Re-baseline counters on resume so paused traffic doesn't spike speed.
            self._initialize_counters()

    def is_paused(self) -> bool:
        return self._paused

    def reset_peaks(self) -> None:
        self._peak_download_bps = 0.0
        self._peak_upload_bps = 0.0

    def get_history(self, seconds: int) -> list[tuple[float, float, float]]:
        """Return samples within the last `seconds`."""
        if not self._history:
            return []
        cutoff = time.time() - seconds
        return [pt for pt in self._history if pt[0] >= cutoff]

    @staticmethod
    def list_adapters() -> list[AdapterInfo]:
        """Enumerate physical/logical network adapters with status, speed, and IP addresses."""
        try:
            stats = psutil.net_if_stats() or {}
            addrs = psutil.net_if_addrs() or {}
        except Exception:
            return []

        result: list[AdapterInfo] = []
        for name, st in stats.items():
            if _is_ignored_adapter(name):
                continue
            ipv4 = ""
            ipv6 = ""
            for addr in addrs.get(name, []):
                if addr.family == socket.AF_INET and not ipv4:
                    if not addr.address.startswith("169.254."):
                        ipv4 = addr.address
                elif addr.family == socket.AF_INET6 and not ipv6:
                    if not addr.address.startswith("fe80:"):
                        ipv6 = addr.address.split("%")[0]
            result.append(
                AdapterInfo(
                    name=name,
                    adapter_type=classify_adapter(name),
                    is_up=bool(st.isup),
                    speed_mbps=int(st.speed or 0),
                    ipv4=ipv4,
                    ipv6=ipv6,
                )
            )

        # Sort: up adapters with IPv4 first, then up adapters, then down adapters
        result.sort(key=lambda a: (not a.is_up, not bool(a.ipv4), a.name.lower()))
        return result

    def sample(self) -> NetworkSnapshot:
        """Take a network I/O measurement and compute accurate download/upload speeds."""
        now_mono = time.monotonic()
        now_wall = time.time()
        adapters = self.list_adapters()

        try:
            raw_counters = psutil.net_io_counters(pernic=True) or {}
        except Exception:
            raw_counters = {}

        current_counters: dict[str, tuple[int, int]] = {
            name: (c.bytes_recv, c.bytes_sent)
            for name, c in raw_counters.items()
            if not _is_ignored_adapter(name)
        }

        if self._paused:
            self._last_counters = current_counters
            self._last_time = now_mono
            active = self._pick_active_adapter(adapters)
            return NetworkSnapshot(
                timestamp=now_wall,
                adapter_name=self._selected_adapter,
                download_bps=0.0,
                upload_bps=0.0,
                peak_download_bps=self._peak_download_bps,
                peak_upload_bps=self._peak_upload_bps,
                delta_rx_bytes=0,
                delta_tx_bytes=0,
                is_connected=any(a.is_up and bool(a.ipv4) for a in adapters),
                active_adapter=active,
                adapters=adapters,
            )

        elapsed = (now_mono - self._last_time) if self._last_time is not None else 0.0
        # Guard against zero/tiny elapsed or huge sleep/wake resume jumps (> 30s)
        valid_interval = 0.05 <= elapsed <= 30.0

        delta_rx = 0
        delta_tx = 0
        if valid_interval:
            target_names = (
                [self._selected_adapter]
                if self._selected_adapter != "All Adapters"
                else list(current_counters.keys())
            )
            for name in target_names:
                if name in current_counters and name in self._last_counters:
                    cur_rx, cur_tx = current_counters[name]
                    prev_rx, prev_tx = self._last_counters[name]
                    # Counter reset / adapter reconnect guard
                    if cur_rx >= prev_rx:
                        delta_rx += cur_rx - prev_rx
                    if cur_tx >= prev_tx:
                        delta_tx += cur_tx - prev_tx

        self._last_counters = current_counters
        self._last_time = now_mono

        rx_bps = (delta_rx / elapsed) if valid_interval else 0.0
        tx_bps = (delta_tx / elapsed) if valid_interval else 0.0

        if rx_bps > self._peak_download_bps:
            self._peak_download_bps = rx_bps
        if tx_bps > self._peak_upload_bps:
            self._peak_upload_bps = tx_bps

        self._history.append((now_wall, rx_bps, tx_bps))

        active = self._pick_active_adapter(adapters)
        if self._selected_adapter == "All Adapters":
            is_connected = any(a.is_up and (bool(a.ipv4) or bool(a.ipv6)) for a in adapters)
        else:
            is_connected = active is not None and active.is_up

        return NetworkSnapshot(
            timestamp=now_wall,
            adapter_name=self._selected_adapter,
            download_bps=rx_bps,
            upload_bps=tx_bps,
            peak_download_bps=self._peak_download_bps,
            peak_upload_bps=self._peak_upload_bps,
            delta_rx_bytes=delta_rx,
            delta_tx_bytes=delta_tx,
            is_connected=is_connected,
            active_adapter=active,
            adapters=adapters,
        )

    def _pick_active_adapter(self, adapters: list[AdapterInfo]) -> AdapterInfo | None:
        if self._selected_adapter != "All Adapters":
            for a in adapters:
                if a.name == self._selected_adapter:
                    return a
            return None
        for a in adapters:
            if a.is_up and a.ipv4 and a.adapter_type in ("Wi-Fi", "Ethernet"):
                return a
        for a in adapters:
            if a.is_up and a.ipv4:
                return a
        return adapters[0] if adapters else None
