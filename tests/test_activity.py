"""Tests for ActivityMonitor."""

from types import SimpleNamespace
from unittest.mock import patch

from netspeed.activity import ActivityMonitor


def test_activity_monitor_snapshot() -> None:
    fake_conns = [
        SimpleNamespace(
            pid=1234,
            type=1,
            laddr=SimpleNamespace(ip="192.168.1.10", port=51234),
            raddr=SimpleNamespace(ip="93.184.216.34", port=443),
            status="ESTABLISHED",
        ),
        SimpleNamespace(
            pid=1234,
            type=2,
            laddr=SimpleNamespace(ip="0.0.0.0", port=5353),
            raddr=None,
            status="NONE",
        ),
    ]
    fake_proc = SimpleNamespace(name=lambda: "chrome.exe")

    with (
        patch("netspeed.activity.psutil.net_connections", return_value=fake_conns),
        patch("netspeed.activity.psutil.Process", return_value=fake_proc),
    ):
        am = ActivityMonitor()
        entries, summaries = am.snapshot()
        assert len(entries) == 2
        assert len(summaries) == 1
        assert summaries[0].process_name == "chrome.exe"
        assert summaries[0].established_count == 1
        assert summaries[0].connection_count == 2
