"""Tests for NetworkMonitor speed calculation, adapter handling, and sleep/wake guards."""

from types import SimpleNamespace
from unittest.mock import patch

from netspeed.monitor import NetworkMonitor, classify_adapter


def _nic(rx: int, tx: int) -> SimpleNamespace:
    return SimpleNamespace(bytes_recv=rx, bytes_sent=tx)


def test_classify_adapter() -> None:
    assert classify_adapter("Wi-Fi") == "Wi-Fi"
    assert classify_adapter("Ethernet 2") == "Ethernet"
    assert classify_adapter("Loopback Pseudo-Interface 1") == "Loopback"
    assert classify_adapter("WireGuard Tunnel") == "VPN"


def test_monitor_accurate_speed_calculation() -> None:
    t_values = iter([100.0, 102.0])
    counters_seq = iter([
        {"Wi-Fi": _nic(1000, 500)},
        {"Wi-Fi": _nic(1000 + 2_000_000, 500 + 500_000)},
    ])

    with (
        patch("netspeed.monitor.time.monotonic", side_effect=lambda: next(t_values)),
        patch("netspeed.monitor.psutil.net_io_counters", side_effect=lambda pernic=True: next(counters_seq)),
        patch("netspeed.monitor.psutil.net_if_stats", return_value={}),
        patch("netspeed.monitor.psutil.net_if_addrs", return_value={}),
    ):
        mon = NetworkMonitor()
        snap = mon.sample()

        assert snap.delta_rx_bytes == 2_000_000
        assert snap.delta_tx_bytes == 500_000
        assert abs(snap.download_bps - 1_000_000.0) < 1e-3
        assert abs(snap.upload_bps - 250_000.0) < 1e-3


def test_monitor_sleep_wake_and_counter_reset_guard() -> None:
    # 120s jump simulates sleep/wake -> should be ignored (0 speed, 0 delta)
    t_values = iter([10.0, 130.0, 131.0])
    counters_seq = iter([
        {"Ethernet": _nic(5000, 5000)},
        {"Ethernet": _nic(50_000_000, 50_000_000)},
        {"Ethernet": _nic(100, 50)},  # counter reset / reconnect
    ])

    with (
        patch("netspeed.monitor.time.monotonic", side_effect=lambda: next(t_values)),
        patch("netspeed.monitor.psutil.net_io_counters", side_effect=lambda pernic=True: next(counters_seq)),
        patch("netspeed.monitor.psutil.net_if_stats", return_value={}),
        patch("netspeed.monitor.psutil.net_if_addrs", return_value={}),
    ):
        mon = NetworkMonitor()
        snap_wake = mon.sample()
        assert snap_wake.download_bps == 0.0
        assert snap_wake.delta_rx_bytes == 0

        snap_reset = mon.sample()
        assert snap_reset.download_bps == 0.0
        assert snap_reset.upload_bps == 0.0
