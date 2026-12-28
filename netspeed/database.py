"""SQLite persistence for network usage statistics and historical queries."""

from __future__ import annotations

import csv
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable

from .config import get_app_data_dir


@dataclass(frozen=True)
class UsageSummary:
    download_bytes: int
    upload_bytes: int

    @property
    def total_bytes(self) -> int:
        return self.download_bytes + self.upload_bytes


@dataclass(frozen=True)
class UsageBucket:
    label: str
    period_start: str
    download_bytes: int
    upload_bytes: int


class StatsDatabase:
    """Lightweight SQLite store for hourly-bucketed network usage."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._path = db_path or (get_app_data_dir() / "stats.db")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self._path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._pending_rx = 0
        self._pending_tx = 0
        self._pending_peak_rx = 0.0
        self._pending_peak_tx = 0.0
        self._last_flush = time.monotonic()
        self._init_schema()
        self.prune_old_records(retention_days=30)

    @property
    def path(self) -> Path:
        return self._path

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS hourly_usage (
                    hour_key TEXT PRIMARY KEY,
                    date_key TEXT NOT NULL,
                    download_bytes INTEGER NOT NULL DEFAULT 0,
                    upload_bytes INTEGER NOT NULL DEFAULT 0,
                    peak_download_bps REAL NOT NULL DEFAULT 0,
                    peak_upload_bps REAL NOT NULL DEFAULT 0
                );
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_hourly_date ON hourly_usage(date_key);"
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS totals (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    total_download_bytes INTEGER NOT NULL DEFAULT 0,
                    total_upload_bytes INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            self._conn.execute(
                """
                INSERT OR IGNORE INTO totals (id, total_download_bytes, total_upload_bytes)
                VALUES (1, 0, 0);
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS session_activity (
                    process_name TEXT PRIMARY KEY,
                    pid INTEGER NOT NULL DEFAULT 0,
                    connection_count INTEGER NOT NULL DEFAULT 0,
                    established_count INTEGER NOT NULL DEFAULT 0,
                    listening_count INTEGER NOT NULL DEFAULT 0,
                    protocols TEXT NOT NULL DEFAULT '',
                    remote_endpoints TEXT NOT NULL DEFAULT ''
                );
                """
            )
            self._conn.commit()

    def record_sample(
        self,
        delta_rx_bytes: int,
        delta_tx_bytes: int,
        rx_bps: float,
        tx_bps: float,
        flush_interval_sec: float = 10.0,
    ) -> None:
        """Buffer incoming byte deltas and flush periodically to minimize disk writes."""
        rx = max(0, int(delta_rx_bytes))
        tx = max(0, int(delta_tx_bytes))
        with self._lock:
            self._pending_rx += rx
            self._pending_tx += tx
            if rx_bps > self._pending_peak_rx:
                self._pending_peak_rx = float(rx_bps)
            if tx_bps > self._pending_peak_tx:
                self._pending_peak_tx = float(tx_bps)

            now = time.monotonic()
            if (now - self._last_flush) >= flush_interval_sec and (
                self._pending_rx > 0 or self._pending_tx > 0
            ):
                self._flush_locked()

    def flush(self) -> None:
        """Force flush buffered usage to SQLite immediately."""
        with self._lock:
            if self._pending_rx > 0 or self._pending_tx > 0:
                self._flush_locked()

    def _flush_locked(self) -> None:
        now_dt = datetime.now()
        hour_key = now_dt.strftime("%Y-%m-%d %H:00")
        date_key = now_dt.strftime("%Y-%m-%d")
        rx = self._pending_rx
        tx = self._pending_tx
        peak_rx = self._pending_peak_rx
        peak_tx = self._pending_peak_tx

        self._conn.execute(
            """
            INSERT INTO hourly_usage (
                hour_key, date_key, download_bytes, upload_bytes,
                peak_download_bps, peak_upload_bps
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(hour_key) DO UPDATE SET
                download_bytes = download_bytes + excluded.download_bytes,
                upload_bytes = upload_bytes + excluded.upload_bytes,
                peak_download_bps = MAX(peak_download_bps, excluded.peak_download_bps),
                peak_upload_bps = MAX(peak_upload_bps, excluded.peak_upload_bps);
            """,
            (hour_key, date_key, rx, tx, peak_rx, peak_tx),
        )
        self._conn.execute(
            """
            UPDATE totals
            SET total_download_bytes = total_download_bytes + ?,
                total_upload_bytes = total_upload_bytes + ?
            WHERE id = 1;
            """,
            (rx, tx),
        )
        self._conn.commit()
        self._pending_rx = 0
        self._pending_tx = 0
        self._pending_peak_rx = 0.0
        self._pending_peak_tx = 0.0
        self._last_flush = time.monotonic()
        self.prune_old_records(retention_days=30)

    def prune_old_records(self, retention_days: int = 30) -> int:
        """Delete usage history older than `retention_days` to save storage space."""
        cutoff = (datetime.now() - timedelta(days=retention_days)).strftime("%Y-%m-%d")
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM hourly_usage WHERE date_key < ?;", (cutoff,)
            )
            deleted = cur.rowcount or 0
            if deleted > 0:
                self._conn.commit()
        return deleted

    def clear_all(self) -> None:
        """Clear all recorded usage statistics (used by Full App Reset)."""
        with self._lock:
            self._pending_rx = 0
            self._pending_tx = 0
            self._pending_peak_rx = 0.0
            self._pending_peak_tx = 0.0
            self._conn.execute("DELETE FROM hourly_usage;")
            self._conn.execute(
                "UPDATE totals SET total_download_bytes = 0, total_upload_bytes = 0 WHERE id = 1;"
            )
            self._conn.execute("DELETE FROM session_activity;")
            self._conn.commit()

    def clear_session_activity(self) -> None:
        """Clear recorded network activity (called on system restart)."""
        with self._lock:
            self._conn.execute("DELETE FROM session_activity;")
            self._conn.commit()

    def upsert_session_activity(self, summaries: list[object]) -> None:
        """Persist observed per-process network activity for the current boot session."""
        if not summaries:
            return
        with self._lock:
            for s in summaries:
                self._conn.execute(
                    """
                    INSERT INTO session_activity (
                        process_name, pid, connection_count, established_count,
                        listening_count, protocols, remote_endpoints
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(process_name) DO UPDATE SET
                        pid = excluded.pid,
                        connection_count = MAX(connection_count, excluded.connection_count),
                        established_count = MAX(established_count, excluded.established_count),
                        listening_count = MAX(listening_count, excluded.listening_count),
                        protocols = excluded.protocols,
                        remote_endpoints = CASE
                            WHEN excluded.remote_endpoints != '-' THEN excluded.remote_endpoints
                            ELSE session_activity.remote_endpoints
                        END;
                    """,
                    (
                        getattr(s, "process_name", ""),
                        int(getattr(s, "pid", 0)),
                        int(getattr(s, "connection_count", 0)),
                        int(getattr(s, "established_count", 0)),
                        int(getattr(s, "listening_count", 0)),
                        str(getattr(s, "protocols", "")),
                        str(getattr(s, "remote_endpoints", "-")),
                    ),
                )
            self._conn.commit()

    def get_session_activity(self) -> list[tuple[int, str, int, int, int, str, str]]:
        """Return recorded per-process activity for the current boot session."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT pid, process_name, connection_count, established_count,
                       listening_count, protocols, remote_endpoints
                FROM session_activity
                ORDER BY established_count DESC, connection_count DESC, process_name ASC;
                """
            ).fetchall()
        return [
            (
                int(r["pid"]),
                str(r["process_name"]),
                int(r["connection_count"]),
                int(r["established_count"]),
                int(r["listening_count"]),
                str(r["protocols"]),
                str(r["remote_endpoints"]),
            )
            for r in rows
        ]

    def get_today_usage(self) -> UsageSummary:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            row = self._conn.execute(
                """
                SELECT COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key = ?;
                """,
                (today,),
            ).fetchone()
            return UsageSummary(
                download_bytes=int(row["rx"]) + self._pending_rx,
                upload_bytes=int(row["tx"]) + self._pending_tx,
            )

    def get_weekly_usage(self) -> UsageSummary:
        start_date = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
        with self._lock:
            row = self._conn.execute(
                """
                SELECT COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key >= ?;
                """,
                (start_date,),
            ).fetchone()
            return UsageSummary(
                download_bytes=int(row["rx"]) + self._pending_rx,
                upload_bytes=int(row["tx"]) + self._pending_tx,
            )

    def get_monthly_usage(self) -> UsageSummary:
        month_prefix = datetime.now().strftime("%Y-%m") + "%"
        with self._lock:
            row = self._conn.execute(
                """
                SELECT COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key LIKE ?;
                """,
                (month_prefix,),
            ).fetchone()
            return UsageSummary(
                download_bytes=int(row["rx"]) + self._pending_rx,
                upload_bytes=int(row["tx"]) + self._pending_tx,
            )

    def get_total_usage(self) -> UsageSummary:
        with self._lock:
            row = self._conn.execute(
                "SELECT total_download_bytes AS rx, total_upload_bytes AS tx FROM totals WHERE id = 1;"
            ).fetchone()
            return UsageSummary(
                download_bytes=int(row["rx"]) + self._pending_rx,
                upload_bytes=int(row["tx"]) + self._pending_tx,
            )

    def get_hourly_series(self, hours: int = 24) -> list[UsageBucket]:
        """Return hourly usage buckets for the last `hours` hours."""
        now = datetime.now().replace(minute=0, second=0, microsecond=0)
        start = now - timedelta(hours=hours - 1)
        start_key = start.strftime("%Y-%m-%d %H:00")
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT hour_key, download_bytes, upload_bytes
                FROM hourly_usage
                WHERE hour_key >= ?
                ORDER BY hour_key ASC;
                """,
                (start_key,),
            ).fetchall()
            pending_rx = self._pending_rx
            pending_tx = self._pending_tx

        by_key = {r["hour_key"]: (int(r["download_bytes"]), int(r["upload_bytes"])) for r in rows}
        current_key = now.strftime("%Y-%m-%d %H:00")
        result: list[UsageBucket] = []
        for i in range(hours):
            dt = start + timedelta(hours=i)
            key = dt.strftime("%Y-%m-%d %H:00")
            rx, tx = by_key.get(key, (0, 0))
            if key == current_key:
                rx += pending_rx
                tx += pending_tx
            result.append(
                UsageBucket(
                    label=dt.strftime("%H:%M"),
                    period_start=key,
                    download_bytes=rx,
                    upload_bytes=tx,
                )
            )
        return result

    def get_daily_series(self, days: int = 14) -> list[UsageBucket]:
        """Return daily usage buckets for the last `days` days."""
        today = datetime.now().date()
        start = today - timedelta(days=days - 1)
        start_key = start.strftime("%Y-%m-%d")
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT date_key,
                       COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key >= ?
                GROUP BY date_key
                ORDER BY date_key ASC;
                """,
                (start_key,),
            ).fetchall()
            pending_rx = self._pending_rx
            pending_tx = self._pending_tx

        by_key = {r["date_key"]: (int(r["rx"]), int(r["tx"])) for r in rows}
        today_key = today.strftime("%Y-%m-%d")
        result: list[UsageBucket] = []
        for i in range(days):
            d = start + timedelta(days=i)
            key = d.strftime("%Y-%m-%d")
            rx, tx = by_key.get(key, (0, 0))
            if key == today_key:
                rx += pending_rx
                tx += pending_tx
            result.append(
                UsageBucket(
                    label=d.strftime("%b %d"),
                    period_start=key,
                    download_bytes=rx,
                    upload_bytes=tx,
                )
            )
        return result

    def get_weekly_series(self, weeks: int = 8) -> list[UsageBucket]:
        """Return weekly usage buckets for the last `weeks` weeks (Mon-Sun)."""
        today = datetime.now().date()
        current_monday = today - timedelta(days=today.weekday())
        start_monday = current_monday - timedelta(weeks=weeks - 1)
        start_key = start_monday.strftime("%Y-%m-%d")
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT date_key,
                       COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key >= ?
                GROUP BY date_key;
                """,
                (start_key,),
            ).fetchall()
            pending_rx = self._pending_rx
            pending_tx = self._pending_tx

        day_map = {r["date_key"]: (int(r["rx"]), int(r["tx"])) for r in rows}
        today_key = today.strftime("%Y-%m-%d")
        result: list[UsageBucket] = []
        for w in range(weeks):
            wk_start = start_monday + timedelta(weeks=w)
            rx_sum = 0
            tx_sum = 0
            for d_offset in range(7):
                d_key = (wk_start + timedelta(days=d_offset)).strftime("%Y-%m-%d")
                rx, tx = day_map.get(d_key, (0, 0))
                rx_sum += rx
                tx_sum += tx
                if d_key == today_key:
                    rx_sum += pending_rx
                    tx_sum += pending_tx
            result.append(
                UsageBucket(
                    label=wk_start.strftime("%b %d"),
                    period_start=wk_start.strftime("%Y-%m-%d"),
                    download_bytes=rx_sum,
                    upload_bytes=tx_sum,
                )
            )
        return result

    def get_monthly_series(self, months: int = 12) -> list[UsageBucket]:
        """Return monthly usage buckets for the last `months` months."""
        today = datetime.now().date()
        year = today.year
        month = today.month
        month_keys: list[tuple[int, int]] = []
        for _ in range(months):
            month_keys.append((year, month))
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        month_keys.reverse()

        start_key = f"{month_keys[0][0]:04d}-{month_keys[0][1]:02d}-01"
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT substr(date_key, 1, 7) AS ym,
                       COALESCE(SUM(download_bytes), 0) AS rx,
                       COALESCE(SUM(upload_bytes), 0) AS tx
                FROM hourly_usage
                WHERE date_key >= ?
                GROUP BY ym;
                """,
                (start_key,),
            ).fetchall()
            pending_rx = self._pending_rx
            pending_tx = self._pending_tx

        by_ym = {r["ym"]: (int(r["rx"]), int(r["tx"])) for r in rows}
        current_ym = today.strftime("%Y-%m")
        result: list[UsageBucket] = []
        for y, m in month_keys:
            ym = f"{y:04d}-{m:02d}"
            rx, tx = by_ym.get(ym, (0, 0))
            if ym == current_ym:
                rx += pending_rx
                tx += pending_tx
            label = datetime(y, m, 1).strftime("%b %y")
            result.append(
                UsageBucket(
                    label=label,
                    period_start=ym,
                    download_bytes=rx,
                    upload_bytes=tx,
                )
            )
        return result

    def export_csv(self, file_path: Path, buckets: Iterable[UsageBucket] | None = None) -> int:
        """Export either provided buckets or all hourly records to CSV. Returns row count."""
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if buckets is not None:
            rows_to_write = list(buckets)
            with file_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Period", "Label", "Download (Bytes)", "Upload (Bytes)", "Total (Bytes)"])
                for b in rows_to_write:
                    writer.writerow([
                        b.period_start,
                        b.label,
                        b.download_bytes,
                        b.upload_bytes,
                        b.download_bytes + b.upload_bytes,
                    ])
            return len(rows_to_write)

        self.flush()
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT hour_key, date_key, download_bytes, upload_bytes,
                       peak_download_bps, peak_upload_bps
                FROM hourly_usage
                ORDER BY hour_key ASC;
                """
            ).fetchall()
        with file_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Hour",
                "Date",
                "Download (Bytes)",
                "Upload (Bytes)",
                "Total (Bytes)",
                "Peak Download (B/s)",
                "Peak Upload (B/s)",
            ])
            for r in rows:
                rx = int(r["download_bytes"])
                tx = int(r["upload_bytes"])
                writer.writerow([
                    r["hour_key"],
                    r["date_key"],
                    rx,
                    tx,
                    rx + tx,
                    round(float(r["peak_download_bps"]), 2),
                    round(float(r["peak_upload_bps"]), 2),
                ])
        return len(rows)

    def close(self) -> None:
        self.flush()
        with self._lock:
            self._conn.close()
