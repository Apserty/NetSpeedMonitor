"""Live Monitor view - detailed live throughput and Taskbar Display controls."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import SettingsManager
from ..formatting import format_speed
from ..monitor import NetworkSnapshot
from ..theme import ThemePalette
from ..widgets.toggle_switch import ToggleSwitch


class LiveMonitorView(QWidget):
    """Dedicated Live Monitor page with peak controls and Taskbar Display quick controls."""

    reset_peaks_requested = Signal()

    def __init__(self, settings: SettingsManager, palette: ThemePalette, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._palette = palette

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("Live Monitor")
        title.setObjectName("PageTitle")
        hdr.addWidget(title)
        hdr.addStretch()
        btn_reset = QPushButton("Reset Peak Speeds")
        btn_reset.clicked.connect(self.reset_peaks_requested.emit)
        hdr.addWidget(btn_reset)
        root.addLayout(hdr)

        # Live throughput grid
        grid = QGridLayout()
        grid.setSpacing(12)
        self._dl_lbl = self._add_metric(grid, 0, 0, "CURRENT DOWNLOAD", "0 KB/s")
        self._ul_lbl = self._add_metric(grid, 0, 1, "CURRENT UPLOAD", "0 KB/s")
        self._comb_lbl = self._add_metric(grid, 0, 2, "COMBINED ACTIVITY", "0 KB/s")
        self._peak_dl_lbl = self._add_metric(grid, 1, 0, "SESSION PEAK DOWNLOAD", "0 KB/s")
        self._peak_ul_lbl = self._add_metric(grid, 1, 1, "SESSION PEAK UPLOAD", "0 KB/s")
        self._iface_lbl = self._add_metric(grid, 1, 2, "ACTIVE INTERFACE", "All Adapters")
        root.addLayout(grid)

        # Taskbar Display quick controls card
        tb_card = QFrame()
        tb_card.setObjectName("Card")
        tb_lay = QVBoxLayout(tb_card)
        tb_lay.setContentsMargins(16, 14, 16, 14)
        tb_lay.setSpacing(12)

        tb_t = QLabel("Taskbar Speed & Graph Display")
        tb_t.setObjectName("SectionTitle")
        tb_lay.addWidget(tb_t)

        ctrl_grid = QGridLayout()
        ctrl_grid.setSpacing(12)

        ctrl_grid.addWidget(QLabel("Enable Taskbar Display (ON / OFF)"), 0, 0)
        self._sw_tb = ToggleSwitch(bool(settings.get("taskbar_enabled", True)))
        self._sw_tb.toggled_changed.connect(lambda v: settings.set("taskbar_enabled", v))
        ctrl_grid.addWidget(self._sw_tb, 0, 1)

        ctrl_grid.addWidget(QLabel("Taskbar Position"), 0, 2)
        self._pos_combo = QComboBox()
        self._pos_combo.addItem("Right (Near Tray)", "right")
        self._pos_combo.addItem("Left", "left")
        self._pos_combo.currentIndexChanged.connect(
            lambda: settings.set("taskbar_position", self._pos_combo.currentData())
        )
        ctrl_grid.addWidget(self._pos_combo, 0, 3)

        ctrl_grid.addWidget(QLabel("Font Size (pt)"), 1, 0)
        self._font_spin = QSpinBox()
        self._font_spin.setRange(7, 14)
        self._font_spin.setValue(int(settings.get("taskbar_font_size", 9)))
        self._font_spin.valueChanged.connect(lambda v: settings.set("taskbar_font_size", v))
        ctrl_grid.addWidget(self._font_spin, 1, 1)

        tb_lay.addLayout(ctrl_grid)
        root.addWidget(tb_card)
        root.addStretch()

        self.sync_from_settings()
        self.apply_theme(palette)

    @staticmethod
    def _add_metric(grid: QGridLayout, row: int, col: int, title: str, initial: str) -> QLabel:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        t = QLabel(title)
        t.setObjectName("MutedLabel")
        v = QLabel(initial)
        v.setObjectName("CardMetric")
        lay.addWidget(t)
        lay.addWidget(v)
        grid.addWidget(card, row, col)
        return v

    def sync_from_settings(self) -> None:
        self._sw_tb.setCheckedSilent(bool(self._settings.get("taskbar_enabled", True)))
        self._pos_combo.blockSignals(True)
        idx = self._pos_combo.findData(self._settings.get("taskbar_position", "right"))
        if idx >= 0:
            self._pos_combo.setCurrentIndex(idx)
        self._pos_combo.blockSignals(False)
        self._font_spin.blockSignals(True)
        self._font_spin.setValue(int(self._settings.get("taskbar_font_size", 9)))
        self._font_spin.blockSignals(False)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        dl_c = str(self._settings.get("download_color", palette.download))
        ul_c = str(self._settings.get("upload_color", palette.upload))
        self._dl_lbl.setStyleSheet(f"color: {dl_c};")
        self._peak_dl_lbl.setStyleSheet(f"color: {dl_c};")
        self._ul_lbl.setStyleSheet(f"color: {ul_c};")
        self._peak_ul_lbl.setStyleSheet(f"color: {ul_c};")
        self._comb_lbl.setStyleSheet(f"color: {palette.accent};")

    def update_snapshot(self, snapshot: NetworkSnapshot) -> None:
        u = str(self._settings.get("speed_unit", "auto"))
        self._dl_lbl.setText(format_speed(snapshot.download_bps, u))  # type: ignore[arg-type]
        self._ul_lbl.setText(format_speed(snapshot.upload_bps, u))  # type: ignore[arg-type]
        self._comb_lbl.setText(format_speed(snapshot.download_bps + snapshot.upload_bps, u))  # type: ignore[arg-type]
        self._peak_dl_lbl.setText(format_speed(snapshot.peak_download_bps, u))  # type: ignore[arg-type]
        self._peak_ul_lbl.setText(format_speed(snapshot.peak_upload_bps, u))  # type: ignore[arg-type]
        iface = snapshot.active_adapter.name if snapshot.active_adapter else snapshot.adapter_name
        self._iface_lbl.setText(iface)
