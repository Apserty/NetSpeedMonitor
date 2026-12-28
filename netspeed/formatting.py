"""Formatting utilities for network speeds, data volumes, and durations."""

from __future__ import annotations

from typing import Literal

SpeedUnitMode = Literal["auto", "kbps", "mbps"]


def format_speed(bytes_per_sec: float, unit_mode: SpeedUnitMode = "auto") -> str:
    """Format a byte/sec rate into a human-readable speed string.

    Args:
        bytes_per_sec: Throughput in bytes per second.
        unit_mode: 'auto' (KB/s or MB/s or GB/s), 'kbps' (always KB/s), or 'mbps' (always MB/s).
    """
    bps = max(0.0, float(bytes_per_sec))

    if unit_mode == "kbps":
        kb = bps / 1024.0
        if kb >= 1000.0:
            return f"{kb:,.0f} KB/s"
        if kb >= 100.0:
            return f"{kb:.0f} KB/s"
        return f"{kb:.1f} KB/s"

    if unit_mode == "mbps":
        mb = bps / (1024.0 * 1024.0)
        if mb >= 100.0:
            return f"{mb:.1f} MB/s"
        return f"{mb:.2f} MB/s"

    # Auto mode: B/s -> KB/s -> MB/s -> GB/s (using KB/s for < 1 MB/s as in spec)
    kb = bps / 1024.0
    if kb < 1000.0:
        if kb == 0.0:
            return "0 KB/s"
        if kb < 10.0:
            return f"{kb:.1f} KB/s"
        return f"{kb:.0f} KB/s"

    mb = bps / (1024.0 * 1024.0)
    if mb < 1000.0:
        if mb >= 100.0:
            return f"{mb:.1f} MB/s"
        return f"{mb:.2f} MB/s"

    gb = mb / 1024.0
    return f"{gb:.2f} GB/s"


def format_bytes(num_bytes: int | float) -> str:
    """Format a total byte count into B, KB, MB, GB, or TB."""
    b = max(0.0, float(num_bytes))
    if b < 1024.0:
        return f"{int(b)} B"
    kb = b / 1024.0
    if kb < 1024.0:
        return f"{kb:.1f} KB"
    mb = kb / 1024.0
    if mb < 1024.0:
        return f"{mb:.2f} MB"
    gb = mb / 1024.0
    if gb < 1024.0:
        return f"{gb:.2f} GB"
    tb = gb / 1024.0
    return f"{tb:.2f} TB"


def format_link_speed(mbps: int | float | None) -> str:
    """Format adapter link speed in Mbps / Gbps."""
    if not mbps or mbps <= 0:
        return "Unknown"
    if mbps >= 1000:
        gbps = mbps / 1000.0
        return f"{gbps:g} Gbps"
    return f"{int(mbps)} Mbps"
