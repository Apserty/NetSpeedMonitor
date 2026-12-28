"""Main application controller wiring monitor, taskbar display, database, tray, and UI."""

from __future__ import annotations

import sys
from pathlib import Path

import psutil
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import __app_name__
from .activity import ActivityMonitor
from .config import SettingsManager
from .database import StatsDatabase
from .installer import ensure_installed_flow, run_uninstall_flow
from .main_window import MainWindow
from .monitor import NetworkMonitor
from .theme import get_palette
from .tray import SystemTrayManager
from .widgets.taskbar_display import TaskbarSpeedDisplay
from .win_integration import set_startup_enabled

SINGLE_INSTANCE_SERVER_NAME = "NetSpeedMonitor_SingleInstance_IPC"


def get_asset_path(filename: str) -> Path:
    """Resolve asset path both in source tree and inside PyInstaller bundle."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / filename


def load_app_icon() -> QIcon:
    ico = get_asset_path("icon.ico")
    if ico.exists():
        return QIcon(str(ico))
    png = get_asset_path("icon.png")
    if png.exists():
        return QIcon(str(png))
    return QIcon()


class NetSpeedController(QObject):
    """Coordinates polling timers, taskbar display, dashboard, tray, and persistence."""

    def __init__(self, app: QApplication, start_minimized: bool = False) -> None:
        super().__init__(app)
        self._app = app
        self._icon = load_app_icon()
        self._app.setWindowIcon(self._icon)
        self._app.setQuitOnLastWindowClosed(False)

        self.settings = SettingsManager()
        self.db = StatsDatabase()
        self.monitor = NetworkMonitor()
        self.activity_monitor = ActivityMonitor()

        # Clear network activity whenever the system has restarted
        self._check_system_restart()

        # Restore adapter selection
        self.monitor.set_selected_adapter(str(self.settings.get("selected_adapter", "All Adapters")))
        self.monitor.set_paused(not bool(self.settings.get("monitoring_enabled", True)))

        palette = get_palette(str(self.settings.get("theme", "dark")))

        self.main_window = MainWindow(self._icon, self.settings, self.db, palette)
        self.taskbar_display = TaskbarSpeedDisplay(self.settings)
        self.tray = SystemTrayManager(self._icon, self.settings)

        self._tick_count = 0
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._on_tick)

        self._connect_signals()
        self._apply_all_settings()
        self._sync_startup_registry()

        # Start polling immediately
        interval = int(self.settings.get("refresh_interval_ms", 1000))
        self._poll_timer.start(max(250, interval))
        self._on_tick()

        # Open dashboard only when launched manually (not --minimized on boot)
        if not start_minimized:
            self.main_window.show()

        # Taskbar display starts automatically when enabled
        if bool(self.settings.get("taskbar_enabled", True)):
            self.taskbar_display.show()
        else:
            self.taskbar_display.hide()

    def _check_system_restart(self) -> None:
        try:
            current_boot = float(psutil.boot_time())
        except Exception:
            return
        last_boot = float(self.settings.get("last_boot_time", 0.0) or 0.0)
        if abs(current_boot - last_boot) > 5.0:
            self.db.clear_session_activity()
            self.settings.set("last_boot_time", current_boot)

    def _connect_signals(self) -> None:
        self.settings.setting_changed.connect(self._on_setting_changed)
        self.settings.settings_reloaded.connect(self._on_settings_reloaded)

        self.main_window.dashboard_view.adapter_selected.connect(self._on_adapter_selected)
        self.main_window.live_view.reset_peaks_requested.connect(self.monitor.reset_peaks)
        self.main_window.settings_view.full_reset_requested.connect(self._perform_full_reset)

        self.taskbar_display.open_dashboard_requested.connect(self.show_dashboard)
        self.taskbar_display.open_settings_requested.connect(self.show_settings)
        self.taskbar_display.disable_requested.connect(lambda: self.settings.set("taskbar_enabled", False))

        self.tray.open_dashboard_requested.connect(self.show_dashboard)
        self.tray.open_settings_requested.connect(self.show_settings)
        self.tray.toggle_taskbar_requested.connect(
            lambda: self.settings.set("taskbar_enabled", not bool(self.settings.get("taskbar_enabled", True)))
        )
        self.tray.toggle_pause_requested.connect(self._toggle_pause)
        self.tray.exit_requested.connect(self.shutdown)

        self._app.aboutToQuit.connect(self.db.close)

    def _on_adapter_selected(self, adapter_name: str) -> None:
        self.monitor.set_selected_adapter(adapter_name)
        self.settings.set("selected_adapter", adapter_name)

    def _toggle_pause(self) -> None:
        paused = not self.monitor.is_paused()
        self.monitor.set_paused(paused)
        self.tray.set_paused(paused)
        self.main_window.set_monitoring_status(
            bool(self.settings.get("monitoring_enabled", True)), paused
        )

    def _perform_full_reset(self) -> None:
        """Reset all settings, clear usage & activity history, and restore defaults."""
        self.db.clear_all()
        self.monitor.set_selected_adapter("All Adapters")
        self.monitor.reset_peaks()
        self.monitor.set_paused(False)
        self.settings.reset_defaults()
        self._check_system_restart()
        self._apply_all_settings()
        self._sync_startup_registry()
        self.main_window.history_view.refresh()
        self.main_window.activity_view.update_activity([], [])

    def _sync_startup_registry(self) -> None:
        enabled = bool(self.settings.get("start_with_windows", True))
        minimized = bool(self.settings.get("launch_minimized", True))
        set_startup_enabled(enabled, minimized)

    def _on_setting_changed(self, key: str, value: object) -> None:
        if key == "theme":
            palette = get_palette(str(value))
            self.main_window.apply_theme(palette)
        elif key in ("download_color", "upload_color"):
            palette = get_palette(str(self.settings.get("theme", "dark")))
            self.main_window.apply_theme(palette)
        elif key == "refresh_interval_ms":
            self._poll_timer.setInterval(max(250, int(value)))  # type: ignore[arg-type]
        elif key == "taskbar_enabled":
            if bool(value):
                self.taskbar_display.show()
            else:
                self.taskbar_display.hide()
            self.tray.sync_menu_state()
            self.main_window.dashboard_view.sync_toggles()
            self.main_window.live_view.sync_from_settings()
            self.main_window.settings_view.sync_from_settings()
        elif key == "taskbar_position":
            self.settings.set("taskbar_custom_x", None)
            self.taskbar_display.reposition()
            self.main_window.dashboard_view.sync_toggles()
            self.main_window.live_view.sync_from_settings()
            self.main_window.settings_view.sync_from_settings()
        elif key == "speed_unit":
            self.taskbar_display.apply_settings()
        elif key.startswith("taskbar_"):
            self.taskbar_display.apply_settings()
            self.main_window.live_view.sync_from_settings()
            self.main_window.settings_view.sync_from_settings()
        elif key == "monitoring_enabled":
            enabled = bool(value)
            self.monitor.set_paused(not enabled)
            self.tray.set_paused(not enabled)
            self.main_window.set_monitoring_status(enabled, not enabled)
            self.main_window.settings_view.sync_from_settings()
        elif key in ("start_with_windows", "launch_minimized"):
            self._sync_startup_registry()
            self.main_window.dashboard_view.sync_toggles()
            self.main_window.settings_view.sync_from_settings()
        elif key == "activity_monitoring_enabled":
            self.main_window.activity_view.sync_from_settings()
            self.main_window.settings_view.sync_from_settings()

    def _on_settings_reloaded(self) -> None:
        self._apply_all_settings()

    def _apply_all_settings(self) -> None:
        palette = get_palette(str(self.settings.get("theme", "dark")))
        self.main_window.apply_theme(palette)
        self.main_window.dashboard_view.sync_toggles()
        self.main_window.live_view.sync_from_settings()
        self.main_window.activity_view.sync_from_settings()
        self.main_window.settings_view.sync_from_settings()
        self.taskbar_display.apply_settings()
        self.tray.sync_menu_state()
        self.main_window.set_monitoring_status(
            bool(self.settings.get("monitoring_enabled", True)),
            self.monitor.is_paused(),
        )

    def _on_tick(self) -> None:
        self._tick_count += 1
        snap = self.monitor.sample()

        if not self.monitor.is_paused() and (snap.delta_rx_bytes > 0 or snap.delta_tx_bytes > 0):
            self.db.record_sample(
                snap.delta_rx_bytes,
                snap.delta_tx_bytes,
                snap.download_bps,
                snap.upload_bps,
            )

        self.taskbar_display.update_speed(snap.download_bps, snap.upload_bps)
        self.tray.update_tooltip(snap.download_bps, snap.upload_bps)

        # Record network activity continuously in background even when dashboard is closed
        entries = []
        summaries = []
        if bool(self.settings.get("activity_monitoring_enabled", True)) and (
            self._tick_count % 3 == 0 or self.main_window.isVisible()
        ):
            entries, summaries = self.activity_monitor.snapshot()
            if summaries and self._tick_count % 3 == 0:
                self.db.upsert_session_activity(summaries)

        if self.main_window.isVisible():
            time_range = int(self.settings.get("graph_time_range_sec", 60))
            history = self.monitor.get_history(time_range)
            self.main_window.dashboard_view.update_view(snap, history, self.db)
            self.main_window.live_view.update_snapshot(snap)
            if bool(self.settings.get("activity_monitoring_enabled", True)) and (entries or summaries):
                # Merge any processes recorded earlier in this boot session
                live_names = {s.process_name for s in summaries}
                from .activity import ProcessActivitySummary

                merged = list(summaries)
                for pid, pname, conn_c, est_c, lst_c, protos, remotes in self.db.get_session_activity():
                    if pname not in live_names:
                        merged.append(
                            ProcessActivitySummary(
                                pid=pid,
                                process_name=pname,
                                connection_count=conn_c,
                                established_count=est_c,
                                listening_count=lst_c,
                                protocols=protos,
                                remote_endpoints=remotes,
                            )
                        )
                self.main_window.activity_view.update_activity(entries, merged)

    def show_dashboard(self) -> None:
        self.main_window.navigate_to("dashboard")
        self.main_window.showNormal()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def show_settings(self) -> None:
        self.main_window.navigate_to("settings")
        self.main_window.showNormal()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def shutdown(self) -> None:
        self._poll_timer.stop()
        self.taskbar_display.hide()
        self.tray.hide()
        self.db.close()
        self.settings.save()
        self.main_window.prepare_force_quit()
        self.main_window.close()
        self._app.quit()


def run_app(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    start_minimized = "--minimized" in args

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    icon = load_app_icon()

    if "--uninstall" in args:
        return run_uninstall_flow(icon)

    if "--portable" not in args and not start_minimized:
        if ensure_installed_flow(icon) == "exit":
            return 0

    # Single-instance check via QLocalSocket
    probe = QLocalSocket()
    probe.connectToServer(SINGLE_INSTANCE_SERVER_NAME)
    if probe.waitForConnected(200):
        probe.write(b"SHOW")
        probe.waitForBytesWritten(200)
        probe.disconnectFromServer()
        return 0

    QLocalServer.removeServer(SINGLE_INSTANCE_SERVER_NAME)
    ipc_server = QLocalServer()
    ipc_server.listen(SINGLE_INSTANCE_SERVER_NAME)

    controller = NetSpeedController(app, start_minimized=start_minimized)

    def _on_new_connection() -> None:
        sock = ipc_server.nextPendingConnection()
        if sock is not None:
            sock.waitForReadyRead(200)
            sock.close()
            controller.show_dashboard()

    ipc_server.newConnection.connect(_on_new_connection)
    exit_code = app.exec()
    ipc_server.close()
    return exit_code
