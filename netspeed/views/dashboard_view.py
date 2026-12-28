"""GlassWire-inspired main Network Dashboard view."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import SettingsManager
from ..database import StatsDatabase
from ..formatting import format_bytes, format_link_speed, format_speed
from ..monitor import NetworkSnapshot
from ..theme import ThemePalette
from ..widgets.graphs import LiveBandwidthGraph
from ..widgets.toggle_switch import ToggleSwitch


class DashboardView(QWidget):
    """Primary dashboard with live cards, floating monitor toggle, graph, and usage summary."""

    adapter_selected = Signal(str)
    time_range_changed = Signal(int)

    TIME_RANGES = [
        ("30s", 30),
        ("1m", 60),
        ("5m", 300),
        ("15m", 900),
        ("1h", 3600),
    ]

    def __init__(self, settings: SettingsManager, palette: ThemePalette, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._palette = palette
        self._range_buttons: dict[int, QPushButton] = {}
        self._known_adapters: list[str] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Header row: Title + Adapter selector
        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Network Dashboard")
        title.setObjectName("PageTitle")
        self._subtitle = QLabel("Real-time bandwidth & interface overview")
        self._subtitle.setObjectName("MutedLabel")
        title_col.addWidget(title)
        title_col.addWidget(self._subtitle)
        header.addLayout(title_col)
        header.addStretch()

        adapter_lbl = QLabel("Adapter:")
        adapter_lbl.setObjectName("MutedLabel")
        self._adapter_combo = QComboBox()
        self._adapter_combo.setMinimumWidth(220)
        self._adapter_combo.addItem("All Adapters")
        self._adapter_combo.currentTextChanged.connect(self._on_adapter_combo_changed)
        header.addWidget(adapter_lbl)
        header.addWidget(self._adapter_combo)
        root.addLayout(header)

        # Top 4 KPI Cards
        cards_grid = QGridLayout()
        cards_grid.setSpacing(12)

        self._dl_card, self._dl_val, self._dl_sub = self._make_kpi_card("DOWNLOAD SPEED", "0 KB/s", "Peak: 0 KB/s")
        self._ul_card, self._ul_val, self._ul_sub = self._make_kpi_card("UPLOAD SPEED", "0 KB/s", "Peak: 0 KB/s")
        self._tot_card, self._tot_val, self._tot_sub = self._make_kpi_card("TOTAL USAGE", "0 B", "↓ 0 B  ↑ 0 B")
        self._conn_card, self._conn_val, self._conn_sub = self._make_kpi_card("CONNECTION STATUS", "Checking...", "-")

        cards_grid.addWidget(self._dl_card, 0, 0)
        cards_grid.addWidget(self._ul_card, 0, 1)
        cards_grid.addWidget(self._tot_card, 0, 2)
        cards_grid.addWidget(self._conn_card, 0, 3)
        root.addLayout(cards_grid)

        # Quick Controls Bar (Taskbar Display + Taskbar Position + Start with Windows)
        ctrl_card = QFrame()
        ctrl_card.setObjectName("HighlightCard")
        ctrl_lay = QHBoxLayout(ctrl_card)
        ctrl_lay.setContentsMargins(16, 10, 16, 10)
        ctrl_lay.setSpacing(18)

        tb_lbl = QLabel("Taskbar Display")
        tb_lbl.setObjectName("SectionTitle")
        self._taskbar_toggle = ToggleSwitch(bool(settings.get("taskbar_enabled", True)))
        self._taskbar_toggle.toggled_changed.connect(
            lambda val: self._settings.set("taskbar_enabled", val)
        )
        ctrl_lay.addWidget(tb_lbl)
        ctrl_lay.addWidget(self._taskbar_toggle)
        ctrl_lay.addSpacing(12)

        pos_lbl = QLabel("Taskbar Position:")
        pos_lbl.setObjectName("MutedLabel")
        self._tb_pos_combo = QComboBox()
        self._tb_pos_combo.addItem("Right (Near Tray)", "right")
        self._tb_pos_combo.addItem("Left", "left")
        idx_pos = self._tb_pos_combo.findData(settings.get("taskbar_position", "right"))
        if idx_pos >= 0:
            self._tb_pos_combo.setCurrentIndex(idx_pos)
        self._tb_pos_combo.currentIndexChanged.connect(
            lambda: self._settings.set("taskbar_position", self._tb_pos_combo.currentData())
        )
        ctrl_lay.addWidget(pos_lbl)
        ctrl_lay.addWidget(self._tb_pos_combo)
        ctrl_lay.addStretch()

        sw_lbl = QLabel("Start with Windows")
        sw_lbl.setObjectName("SectionTitle")
        self._startup_toggle = ToggleSwitch(bool(settings.get("start_with_windows", True)))
        self._startup_toggle.toggled_changed.connect(
            lambda val: self._settings.set("start_with_windows", val)
        )
        ctrl_lay.addWidget(sw_lbl)
        ctrl_lay.addWidget(self._startup_toggle)

        root.addWidget(ctrl_card)

        # Middle section: Large Real-time Bandwidth Graph
        graph_card = QFrame()
        graph_card.setObjectName("Card")
        graph_lay = QVBoxLayout(graph_card)
        graph_lay.setContentsMargins(14, 12, 14, 12)
        graph_lay.setSpacing(8)

        graph_hdr = QHBoxLayout()
        g_title = QLabel("Real-Time Bandwidth")
        g_title.setObjectName("SectionTitle")
        self._combined_lbl = QLabel("Combined: 0 KB/s")
        self._combined_lbl.setObjectName("MutedLabel")
        graph_hdr.addWidget(g_title)
        graph_hdr.addSpacing(12)
        graph_hdr.addWidget(self._combined_lbl)
        graph_hdr.addStretch()

        current_range = int(settings.get("graph_time_range_sec", 60))
        for label, sec in self.TIME_RANGES:
            btn = QPushButton(label)
            btn.setObjectName("RangeButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("selected", sec == current_range)
            btn.clicked.connect(lambda _=False, s=sec: self._select_range(s))
            self._range_buttons[sec] = btn
            graph_hdr.addWidget(btn)

        graph_lay.addLayout(graph_hdr)
        self._graph = LiveBandwidthGraph(palette)
        self._graph.setMinimumHeight(230)
        self._graph.set_time_range(current_range)
        graph_lay.addWidget(self._graph, 1)
        root.addWidget(graph_card, 1)

        # Bottom section: Today / Weekly / Monthly usage
        bottom_grid = QGridLayout()
        bottom_grid.setSpacing(12)
        self._today_card, self._today_val, self._today_sub = self._make_kpi_card("TODAY'S USAGE", "0 B", "↓ 0 B  ↑ 0 B")
        self._week_card, self._week_val, self._week_sub = self._make_kpi_card("WEEKLY USAGE (7D)", "0 B", "↓ 0 B  ↑ 0 B")
        self._month_card, self._month_val, self._month_sub = self._make_kpi_card("MONTHLY USAGE", "0 B", "↓ 0 B  ↑ 0 B")
        bottom_grid.addWidget(self._today_card, 0, 0)
        bottom_grid.addWidget(self._week_card, 0, 1)
        bottom_grid.addWidget(self._month_card, 0, 2)
        root.addLayout(bottom_grid)

        self.apply_theme(palette)

    @staticmethod
    def _make_kpi_card(title: str, value: str, sub: str) -> tuple[QFrame, QLabel, QLabel]:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)

        lbl_title = QLabel(title)
        lbl_title.setObjectName("MutedLabel")
        lbl_val = QLabel(value)
        lbl_val.setObjectName("CardMetric")
        lbl_sub = QLabel(sub)
        lbl_sub.setObjectName("MutedLabel")

        lay.addWidget(lbl_title)
        lay.addWidget(lbl_val)
        lay.addWidget(lbl_sub)
        return card, lbl_val, lbl_sub

    def _on_adapter_combo_changed(self, text: str) -> None:
        if text:
            self.adapter_selected.emit(text)

    def _select_range(self, seconds: int) -> None:
        for sec, btn in self._range_buttons.items():
            btn.setProperty("selected", sec == seconds)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._graph.set_time_range(seconds)
        self._settings.set("graph_time_range_sec", seconds)
        self.time_range_changed.emit(seconds)

    def sync_toggles(self) -> None:
        self._taskbar_toggle.setCheckedSilent(bool(self._settings.get("taskbar_enabled", True)))
        self._tb_pos_combo.blockSignals(True)
        idx = self._tb_pos_combo.findData(self._settings.get("taskbar_position", "right"))
        if idx >= 0:
            self._tb_pos_combo.setCurrentIndex(idx)
        self._tb_pos_combo.blockSignals(False)
        self._startup_toggle.setCheckedSilent(bool(self._settings.get("start_with_windows", True)))

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        dl_c = str(self._settings.get("download_color", palette.download))
        ul_c = str(self._settings.get("upload_color", palette.upload))
        self._dl_val.setStyleSheet(f"color: {dl_c};")
        self._ul_val.setStyleSheet(f"color: {ul_c};")
        self._tot_val.setStyleSheet(f"color: {palette.accent};")
        self._graph.apply_theme(palette, dl_c, ul_c)

    def update_view(
        self,
        snapshot: NetworkSnapshot,
        history: list[tuple[float, float, float]],
        db: StatsDatabase,
    ) -> None:
        unit_mode = str(self._settings.get("speed_unit", "auto"))

        # Update adapter list only when changed
        adapter_names = ["All Adapters"] + [a.name for a in snapshot.adapters]
        if adapter_names != self._known_adapters:
            self._known_adapters = adapter_names
            current = self._settings.get("selected_adapter", "All Adapters")
            self._adapter_combo.blockSignals(True)
            self._adapter_combo.clear()
            self._adapter_combo.addItems(adapter_names)
            idx = self._adapter_combo.findText(current)
            self._adapter_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._adapter_combo.blockSignals(False)

        self._dl_val.setText(format_speed(snapshot.download_bps, unit_mode))  # type: ignore[arg-type]
        self._dl_sub.setText(f"Peak: {format_speed(snapshot.peak_download_bps, unit_mode)}")  # type: ignore[arg-type]

        self._ul_val.setText(format_speed(snapshot.upload_bps, unit_mode))  # type: ignore[arg-type]
        self._ul_sub.setText(f"Peak: {format_speed(snapshot.peak_upload_bps, unit_mode)}")  # type: ignore[arg-type]

        combined = snapshot.download_bps + snapshot.upload_bps
        self._combined_lbl.setText(f"Combined: {format_speed(combined, unit_mode)}")  # type: ignore[arg-type]

        if snapshot.is_connected and snapshot.active_adapter:
            act = snapshot.active_adapter
            self._conn_val.setText(f"Connected ({act.adapter_type})")
            self._conn_val.setStyleSheet(f"color: {self._palette.success};")
            ip_txt = act.ipv4 or act.ipv6 or "No IP"
            spd_txt = format_link_speed(act.speed_mbps)
            self._conn_sub.setText(f"{act.name} • {spd_txt} • {ip_txt}")
        else:
            self._conn_val.setText("Disconnected")
            self._conn_val.setStyleSheet(f"color: {self._palette.danger};")
            self._conn_sub.setText("No active network link")

        total = db.get_total_usage()
        today = db.get_today_usage()
        week = db.get_weekly_usage()
        month = db.get_monthly_usage()

        self._tot_val.setText(format_bytes(total.total_bytes))
        self._tot_sub.setText(f"↓ {format_bytes(total.download_bytes)}  ↑ {format_bytes(total.upload_bytes)}")

        self._today_val.setText(format_bytes(today.total_bytes))
        self._today_sub.setText(f"↓ {format_bytes(today.download_bytes)}  ↑ {format_bytes(today.upload_bytes)}")

        self._week_val.setText(format_bytes(week.total_bytes))
        self._week_sub.setText(f"↓ {format_bytes(week.download_bytes)}  ↑ {format_bytes(week.upload_bytes)}")

        self._month_val.setText(format_bytes(month.total_bytes))
        self._month_sub.setText(f"↓ {format_bytes(month.download_bytes)}  ↑ {format_bytes(month.upload_bytes)}")

        self._graph.update_data(history, snapshot.timestamp)
