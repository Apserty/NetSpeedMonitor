"""System Tray integration with context menu."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .config import SettingsManager
from .formatting import format_speed


class SystemTrayManager(QObject):
    """Manages the Windows notification-area icon and right-click menu."""

    open_dashboard_requested = Signal()
    open_settings_requested = Signal()
    toggle_taskbar_requested = Signal()
    toggle_pause_requested = Signal()
    exit_requested = Signal()

    def __init__(self, icon: QIcon, settings: SettingsManager, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._paused = False

        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("NetSpeed Monitor")
        self._tray.activated.connect(self._on_activated)

        self._menu = QMenu()
        self._act_open = QAction("Open Dashboard", self._menu)
        self._act_open.triggered.connect(self.open_dashboard_requested.emit)

        self._act_taskbar = QAction("Disable Taskbar Display", self._menu)
        self._act_taskbar.triggered.connect(self.toggle_taskbar_requested.emit)

        self._act_pause = QAction("Pause Monitoring", self._menu)
        self._act_pause.triggered.connect(self.toggle_pause_requested.emit)

        self._act_settings = QAction("Settings", self._menu)
        self._act_settings.triggered.connect(self.open_settings_requested.emit)

        self._act_exit = QAction("Exit", self._menu)
        self._act_exit.triggered.connect(self.exit_requested.emit)

        self._menu.addAction(self._act_open)
        self._menu.addSeparator()
        self._menu.addAction(self._act_taskbar)
        self._menu.addSeparator()
        self._menu.addAction(self._act_pause)
        self._menu.addAction(self._act_settings)
        self._menu.addSeparator()
        self._menu.addAction(self._act_exit)

        self._tray.setContextMenu(self._menu)
        self.sync_menu_state()
        self._tray.show()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_dashboard_requested.emit()

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        self.sync_menu_state()

    def sync_menu_state(self) -> None:
        tb_on = bool(self._settings.get("taskbar_enabled", True))
        self._act_taskbar.setText("Disable Taskbar Display" if tb_on else "Enable Taskbar Display")
        self._act_pause.setText("Resume Monitoring" if self._paused else "Pause Monitoring")

    def update_tooltip(self, rx_bps: float, tx_bps: float) -> None:
        unit = str(self._settings.get("speed_unit", "auto"))
        if self._paused:
            self._tray.setToolTip("NetSpeed Monitor (Paused)")
        else:
            dl = format_speed(rx_bps, unit)  # type: ignore[arg-type]
            ul = format_speed(tx_bps, unit)  # type: ignore[arg-type]
            self._tray.setToolTip(f"NetSpeed Monitor\n↓ {dl}  ↑ {ul}")

    def hide(self) -> None:
        self._tray.hide()
