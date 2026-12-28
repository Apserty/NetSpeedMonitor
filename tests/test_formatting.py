"""Tests for speed and byte formatting."""

from netspeed.formatting import format_bytes, format_link_speed, format_speed


def test_format_speed_auto() -> None:
    assert format_speed(0, "auto") == "0 KB/s"
    assert format_speed(512, "auto") == "0.5 KB/s"
    assert format_speed(125 * 1024, "auto") == "125 KB/s"
    assert format_speed(2.45 * 1024 * 1024, "auto") == "2.45 MB/s"
    assert format_speed(1.5 * 1024 * 1024 * 1024, "auto") == "1.50 GB/s"


def test_format_speed_fixed_units() -> None:
    assert format_speed(1024, "kbps") == "1.0 KB/s"
    assert format_speed(2.5 * 1024 * 1024, "mbps") == "2.50 MB/s"
    assert format_speed(-50, "auto") == "0 KB/s"


def test_format_bytes() -> None:
    assert format_bytes(0) == "0 B"
    assert format_bytes(500) == "500 B"
    assert format_bytes(2048) == "2.0 KB"
    assert format_bytes(5 * 1024 * 1024) == "5.00 MB"
    assert format_bytes(3 * 1024 * 1024 * 1024) == "3.00 GB"


def test_format_link_speed() -> None:
    assert format_link_speed(None) == "Unknown"
    assert format_link_speed(0) == "Unknown"
    assert format_link_speed(100) == "100 Mbps"
    assert format_link_speed(1000) == "1 Gbps"
    assert format_link_speed(2500) == "2.5 Gbps"
