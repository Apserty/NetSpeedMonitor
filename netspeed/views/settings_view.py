"""Settings view - Display, Taskbar Display, Monitoring, Startup, and Full App Reset."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import SettingsManager
from ..widgets.toggle_switch import ToggleSwitch


class SettingsView(QWidget):
    """Comprehensive persistent settings page with Full App Reset."""

    full_reset_requested = Signal()

    def __init__(self, settings: SettingsManager, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        hdr.addWidget(title)
        hdr.addStretch()

        btn_reset_settings = QPushButton("Reset Settings")
        btn_reset_settings.clicked.connect(self._settings.reset_defaults)
        hdr.addWidget(btn_reset_settings)

        btn_full_reset = QPushButton("Full App Reset")
        btn_full_reset.setStyleSheet("background-color: #DC2626; color: #FFFFFF; border: none; font-weight: 600;")
        btn_full_reset.clicked.connect(self._confirm_full_reset)
        hdr.addWidget(btn_full_reset)
        root.addLayout(hdr)

        # 1. DISPLAY
        disp_card, disp_grid = self._make_section("Display & Appearance")
        disp_grid.addWidget(QLabel("Application Theme"), 0, 0)
        self._theme_combo = QComboBox()
        self._theme_combo.addItem("Dark", "dark")
        self._theme_combo.addItem("Light", "light")
        self._theme_combo.currentIndexChanged.connect(
            lambda: self._settings.set("theme", self._theme_combo.currentData())
        )
        disp_grid.addWidget(self._theme_combo, 0, 1)

        disp_grid.addWidget(QLabel("Speed Units"), 1, 0)
        self._unit_combo = QComboBox()
        self._unit_combo.addItem("Auto (KB/s & MB/s)", "auto")
        self._unit_combo.addItem("Always KB/s", "kbps")
        self._unit_combo.addItem("Always MB/s", "mbps")
        self._unit_combo.currentIndexChanged.connect(
            lambda: self._settings.set("speed_unit", self._unit_combo.currentData())
        )
        disp_grid.addWidget(self._unit_combo, 1, 1)

        disp_grid.addWidget(QLabel("Refresh Interval"), 2, 0)
        self._interval_combo = QComboBox()
        self._interval_combo.addItem("500 ms (Fast)", 500)
        self._interval_combo.addItem("1000 ms (Balanced)", 1000)
        self._interval_combo.addItem("2000 ms (Power Saver)", 2000)
        self._interval_combo.currentIndexChanged.connect(
            lambda: self._settings.set("refresh_interval_ms", self._interval_combo.currentData())
        )
        disp_grid.addWidget(self._interval_combo, 2, 1)

        disp_grid.addWidget(QLabel("Dashboard Download Color"), 3, 0)
        self._dl_color_btn = QPushButton()
        self._dl_color_btn.clicked.connect(lambda: self._pick_color("download_color"))
        disp_grid.addWidget(self._dl_color_btn, 3, 1)

        disp_grid.addWidget(QLabel("Dashboard Upload Color"), 4, 0)
        self._ul_color_btn = QPushButton()
        self._ul_color_btn.clicked.connect(lambda: self._pick_color("upload_color"))
        disp_grid.addWidget(self._ul_color_btn, 4, 1)
        root.addWidget(disp_card)

        # 2. TASKBAR SPEED & GRAPH DISPLAY
        tb_card, tb_grid = self._make_section("Taskbar Speed & Graph Display")
        tb_grid.addWidget(QLabel("Enable Taskbar Speed Display"), 0, 0)
        self._sw_taskbar = ToggleSwitch()
        self._sw_taskbar.toggled_changed.connect(lambda v: self._settings.set("taskbar_enabled", v))
        tb_grid.addWidget(self._sw_taskbar, 0, 1)

        tb_grid.addWidget(QLabel("Taskbar Position"), 1, 0)
        self._tb_pos_combo = QComboBox()
        self._tb_pos_combo.addItem("Right (Near System Tray)", "right")
        self._tb_pos_combo.addItem("Left (Start Side)", "left")
        self._tb_pos_combo.currentIndexChanged.connect(
            lambda: self._settings.set("taskbar_position", self._tb_pos_combo.currentData())
        )
        tb_grid.addWidget(self._tb_pos_combo, 1, 1)

        tb_grid.addWidget(QLabel("Taskbar Font Size (pt)"), 2, 0)
        self._tb_font_spin = QSpinBox()
        self._tb_font_spin.setRange(7, 14)
        self._tb_font_spin.valueChanged.connect(lambda v: self._settings.set("taskbar_font_size", v))
        tb_grid.addWidget(self._tb_font_spin, 2, 1)

        tb_grid.addWidget(QLabel("Taskbar Download Color"), 3, 0)
        self._tb_dl_color_btn = QPushButton()
        self._tb_dl_color_btn.clicked.connect(lambda: self._pick_color("taskbar_download_color"))
        tb_grid.addWidget(self._tb_dl_color_btn, 3, 1)

        tb_grid.addWidget(QLabel("Taskbar Upload Color"), 4, 0)
        self._tb_ul_color_btn = QPushButton()
        self._tb_ul_color_btn.clicked.connect(lambda: self._pick_color("taskbar_upload_color"))
        tb_grid.addWidget(self._tb_ul_color_btn, 4, 1)
        root.addWidget(tb_card)

        # 3. MONITORING
        mon_card, mon_grid = self._make_section("Monitoring")
        mon_grid.addWidget(QLabel("Enable Network Monitoring"), 0, 0)
        self._sw_mon = ToggleSwitch()
        self._sw_mon.toggled_changed.connect(lambda v: self._settings.set("monitoring_enabled", v))
        mon_grid.addWidget(self._sw_mon, 0, 1)

        mon_grid.addWidget(QLabel("Record Network Activity (Processes & Connections)"), 1, 0)
        self._sw_act = ToggleSwitch()
        self._sw_act.toggled_changed.connect(
            lambda v: self._settings.set("activity_monitoring_enabled", v)
        )
        mon_grid.addWidget(self._sw_act, 1, 1)
        root.addWidget(mon_card)

        # 4. STARTUP
        st_card, st_grid = self._make_section("Windows Startup")
        st_grid.addWidget(QLabel("Start Taskbar Display Automatically with Windows"), 0, 0)
        self._sw_startup = ToggleSwitch()
        self._sw_startup.toggled_changed.connect(lambda v: self._settings.set("start_with_windows", v))
        st_grid.addWidget(self._sw_startup, 0, 1)

        st_grid.addWidget(QLabel("Start Minimized (Open Dashboard Only When Launched Manually)"), 1, 0)
        self._sw_min = ToggleSwitch()
        self._sw_min.toggled_changed.connect(lambda v: self._settings.set("launch_minimized", v))
        st_grid.addWidget(self._sw_min, 1, 1)
        root.addWidget(st_card)

        root.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)

        self.sync_from_settings()

    def _confirm_full_reset(self) -> None:
        reply = QMessageBox.question(
            self,
            "Full App Reset",
            "This will reset all settings to their original defaults, clear recorded usage history, "
            "and clear session network activity.\n\nContinue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.full_reset_requested.emit()

    @staticmethod
    def _make_section(title_text: str) -> tuple[QFrame, QGridLayout]:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        title = QLabel(title_text)
        title.setObjectName("SectionTitle")
        lay.addWidget(title)
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setVerticalSpacing(10)
        grid.setHorizontalSpacing(16)
        lay.addLayout(grid)
        return card, grid

    def _pick_color(self, key: str) -> None:
        current = QColor(str(self._settings.get(key)))
        chosen = QColorDialog.getColor(current, self, "Select Color")
        if chosen.isValid():
            self._settings.set(key, chosen.name().upper())
            self.sync_from_settings()

    @staticmethod
    def _set_combo_data(combo: QComboBox, value) -> None:
        combo.blockSignals(True)
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        combo.blockSignals(False)

    def sync_from_settings(self) -> None:
        self._set_combo_data(self._theme_combo, self._settings.get("theme", "dark"))
        self._set_combo_data(self._unit_combo, self._settings.get("speed_unit", "auto"))
        self._set_combo_data(self._interval_combo, self._settings.get("refresh_interval_ms", 1000))
        self._set_combo_data(self._tb_pos_combo, self._settings.get("taskbar_position", "right"))

        for btn, key, fallback in (
            (self._dl_color_btn, "download_color", "#22C55E"),
            (self._ul_color_btn, "upload_color", "#F97316"),
            (self._tb_dl_color_btn, "taskbar_download_color", "#F97316"),
            (self._tb_ul_color_btn, "taskbar_upload_color", "#FACC15"),
        ):
            hex_c = str(self._settings.get(key, fallback))
            btn.setText(hex_c)
            btn.setStyleSheet(f"border-left: 14px solid {hex_c};")

        self._sw_taskbar.setCheckedSilent(bool(self._settings.get("taskbar_enabled", True)))
        self._tb_font_spin.blockSignals(True)
        self._tb_font_spin.setValue(int(self._settings.get("taskbar_font_size", 9)))
        self._tb_font_spin.blockSignals(False)

        self._sw_mon.setCheckedSilent(bool(self._settings.get("monitoring_enabled", True)))
        self._sw_act.setCheckedSilent(bool(self._settings.get("activity_monitoring_enabled", True)))
        self._sw_startup.setCheckedSilent(bool(self._settings.get("start_with_windows", True)))
        self._sw_min.setCheckedSilent(bool(self._settings.get("launch_minimized", True)))
