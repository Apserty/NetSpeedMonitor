"""Sniffnet-inspired Network Activity view (optional lightweight connection & process monitor)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..activity import ConnectionEntry, ProcessActivitySummary
from ..config import SettingsManager
from ..widgets.toggle_switch import ToggleSwitch


class NetworkActivityView(QWidget):
    """Displays active network connections and per-process summaries when enabled."""

    def __init__(self, settings: SettingsManager, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._last_entries: list[ConnectionEntry] = []
        self._last_summaries: list[ProcessActivitySummary] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Network Activity")
        title.setObjectName("PageTitle")
        sub = QLabel(
            "Inspect active network connections and per-process activity using safe Windows APIs (no packet interception)"
        )
        sub.setObjectName("MutedLabel")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        hdr.addLayout(title_col)
        hdr.addStretch()
        root.addLayout(hdr)

        # Control bar
        bar = QFrame()
        bar.setObjectName("Card")
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(14, 10, 14, 10)
        bar_lay.setSpacing(12)

        bar_lay.addWidget(QLabel("Enable Advanced Activity Monitoring"))
        self._toggle = ToggleSwitch(bool(settings.get("activity_monitoring_enabled", False)))
        self._toggle.toggled_changed.connect(self._on_toggle)
        bar_lay.addWidget(self._toggle)
        bar_lay.addSpacing(12)

        self._status_lbl = QLabel("Disabled (lightweight mode)")
        self._status_lbl.setObjectName("MutedLabel")
        bar_lay.addWidget(self._status_lbl)
        bar_lay.addStretch()

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter by process, IP, port, or protocol...")
        self._search_input.setFixedWidth(260)
        self._search_input.textChanged.connect(self._render_tables)
        bar_lay.addWidget(self._search_input)

        root.addWidget(bar)

        # Tabs: Processes & Connections
        self._tabs = QTabWidget()

        self._proc_table = QTableWidget(0, 7)
        self._proc_table.setHorizontalHeaderLabels(
            ["Process", "PID", "Total Conns", "Established", "Listening", "Protocols", "Remote Endpoints"]
        )
        self._configure_table(self._proc_table)

        self._conn_table = QTableWidget(0, 6)
        self._conn_table.setHorizontalHeaderLabels(
            ["Process", "PID", "Protocol", "Local Address", "Remote Address", "Status"]
        )
        self._configure_table(self._conn_table)

        self._tabs.addTab(self._proc_table, "Processes")
        self._tabs.addTab(self._conn_table, "Active Connections")
        root.addWidget(self._tabs, 1)

        self.sync_from_settings()

    @staticmethod
    def _configure_table(table: QTableWidget) -> None:
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        hdr = table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)

    def _on_toggle(self, enabled: bool) -> None:
        self._settings.set("activity_monitoring_enabled", enabled)
        self.sync_from_settings()

    def sync_from_settings(self) -> None:
        enabled = bool(self._settings.get("activity_monitoring_enabled", False))
        self._toggle.setCheckedSilent(enabled)
        if not enabled:
            self._status_lbl.setText("Disabled (lightweight mode)")
            self._proc_table.setRowCount(0)
            self._conn_table.setRowCount(0)
        else:
            self._status_lbl.setText("Active — polling system connections")

    def update_activity(
        self,
        entries: list[ConnectionEntry],
        summaries: list[ProcessActivitySummary],
    ) -> None:
        self._last_entries = entries
        self._last_summaries = summaries
        if bool(self._settings.get("activity_monitoring_enabled", False)):
            self._status_lbl.setText(
                f"{len(summaries)} processes • {len(entries)} active sockets"
            )
        self._render_tables()

    def _render_tables(self) -> None:
        if not bool(self._settings.get("activity_monitoring_enabled", False)):
            return
        q = self._search_input.text().strip().lower()

        filtered_procs = [
            s
            for s in self._last_summaries
            if not q
            or q in s.process_name.lower()
            or q in str(s.pid)
            or q in s.protocols.lower()
            or q in s.remote_endpoints.lower()
        ]
        self._proc_table.setRowCount(len(filtered_procs))
        for r, s in enumerate(filtered_procs):
            vals = [
                s.process_name,
                str(s.pid),
                str(s.connection_count),
                str(s.established_count),
                str(s.listening_count),
                s.protocols,
                s.remote_endpoints,
            ]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c in (1, 2, 3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._proc_table.setItem(r, c, item)

        filtered_conns = [
            e
            for e in self._last_entries
            if not q
            or q in e.process_name.lower()
            or q in str(e.pid)
            or q in e.protocol.lower()
            or q in e.local_addr.lower()
            or q in e.remote_addr.lower()
            or q in e.status.lower()
        ]
        self._conn_table.setRowCount(len(filtered_conns))
        for r, e in enumerate(filtered_conns):
            vals = [e.process_name, str(e.pid), e.protocol, e.local_addr, e.remote_addr, e.status]
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c in (1, 2):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._conn_table.setItem(r, c, item)
