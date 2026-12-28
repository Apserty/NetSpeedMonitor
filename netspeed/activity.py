"""Optional lightweight per-process and active connection monitor using documented APIs."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class ConnectionEntry:
    pid: int
    process_name: str
    protocol: str
    local_addr: str
    remote_addr: str
    status: str


@dataclass(frozen=True)
class ProcessActivitySummary:
    pid: int
    process_name: str
    connection_count: int
    established_count: int
    listening_count: int
    protocols: str
    remote_endpoints: str


class ActivityMonitor:
    """Safe, non-invasive network activity inspector using psutil.net_connections."""

    def __init__(self) -> None:
        self._proc_name_cache: dict[int, str] = {}

    def _resolve_process_name(self, pid: int | None) -> str:
        if not pid or pid <= 0:
            return "System"
        cached = self._proc_name_cache.get(pid)
        if cached is not None:
            return cached
        try:
            name = psutil.Process(pid).name()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            name = f"PID {pid}"
        self._proc_name_cache[pid] = name
        if len(self._proc_name_cache) > 1000:
            # Keep cache bounded
            self._proc_name_cache.clear()
        return name

    @staticmethod
    def _format_addr(addr: object) -> str:
        if not addr:
            return "-"
        ip = getattr(addr, "ip", "")
        port = getattr(addr, "port", "")
        if not ip:
            return "-"
        return f"{ip}:{port}" if port else ip

    def snapshot(self) -> tuple[list[ConnectionEntry], list[ProcessActivitySummary]]:
        """Return active inet connections and per-process connection summaries."""
        try:
            conns = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, OSError):
            return [], []

        entries: list[ConnectionEntry] = []
        proc_groups: dict[tuple[int, str], list[ConnectionEntry]] = defaultdict(list)

        for c in conns:
            pid = int(c.pid or 0)
            pname = self._resolve_process_name(pid)
            proto = "TCP" if c.type == 1 else ("UDP" if c.type == 2 else "OTHER")
            local = self._format_addr(c.laddr)
            remote = self._format_addr(c.raddr)
            status = str(c.status or "-")
            entry = ConnectionEntry(
                pid=pid,
                process_name=pname,
                protocol=proto,
                local_addr=local,
                remote_addr=remote,
                status=status,
            )
            entries.append(entry)
            proc_groups[(pid, pname)].append(entry)

        summaries: list[ProcessActivitySummary] = []
        for (pid, pname), group in proc_groups.items():
            est = sum(1 for e in group if e.status == "ESTABLISHED")
            lst = sum(1 for e in group if e.status == "LISTEN")
            protos = ", ".join(sorted({e.protocol for e in group}))
            remotes = sorted({e.remote_addr for e in group if e.remote_addr != "-"})
            remote_preview = ", ".join(remotes[:3])
            if len(remotes) > 3:
                remote_preview += f" (+{len(remotes) - 3})"
            summaries.append(
                ProcessActivitySummary(
                    pid=pid,
                    process_name=pname,
                    connection_count=len(group),
                    established_count=est,
                    listening_count=lst,
                    protocols=protos,
                    remote_endpoints=remote_preview or "-",
                )
            )

        entries.sort(key=lambda e: (e.status != "ESTABLISHED", e.process_name.lower(), e.pid))
        summaries.sort(key=lambda s: (-s.established_count, -s.connection_count, s.process_name.lower()))
        return entries, summaries
