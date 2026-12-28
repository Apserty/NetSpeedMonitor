"""UI smoke tests for Dashboard, TaskbarSpeedDisplay, MainWindow, and NetSpeedController."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from netspeed.config import SettingsManager
from netspeed.database import StatsDatabase
from netspeed.main_window import MainWindow
from netspeed.monitor import NetworkSnapshot
from netspeed.theme import get_palette
from netspeed.widgets.taskbar_display import TaskbarSpeedDisplay


def _ensure_qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_ui_components_and_taskbar_toggle(tmp_path: Path) -> None:
    _ensure_qapp()
    settings = SettingsManager(settings_path=tmp_path / "settings.json")
    db = StatsDatabase(db_path=tmp_path / "stats.db")
    palette = get_palette("dark")

    win = MainWindow(QIcon(), settings, db, palette)
    tb = TaskbarSpeedDisplay(settings)

    # Toggle taskbar display OFF -> ON via dashboard switch
    win.dashboard_view._taskbar_toggle.setChecked(False)
    assert settings.get("taskbar_enabled") is False
    win.dashboard_view._taskbar_toggle.setChecked(True)
    assert settings.get("taskbar_enabled") is True

    # Position switch left / right
    settings.set("taskbar_position", "left")
    tb.reposition()
    settings.set("taskbar_position", "right")
    tb.reposition()

    # Feed a snapshot and verify no exceptions
    snap = NetworkSnapshot(
        timestamp=1000.0,
        adapter_name="All Adapters",
        download_bps=2_500_000.0,
        upload_bps=128_000.0,
        peak_download_bps=3_000_000.0,
        peak_upload_bps=200_000.0,
        delta_rx_bytes=2_500_000,
        delta_tx_bytes=128_000,
        is_connected=True,
        active_adapter=None,
        adapters=[],
    )
    win.dashboard_view.update_view(snap, [(999.0, 1_000_000.0, 50_000.0), (1000.0, 2_500_000.0, 128_000.0)], db)
    win.live_view.update_snapshot(snap)
    tb.update_speed(snap.download_bps, snap.upload_bps)

    # Navigate all pages
    for page in ("dashboard", "live", "activity", "history", "settings", "about"):
        win.navigate_to(page)

    tb.close()
    win.prepare_force_quit()
    win.close()
    db.close()


def test_controller_lifecycle_and_full_reset(tmp_path: Path, monkeypatch) -> None:
    import netspeed.config as cfg_mod
    import netspeed.database as db_mod

    monkeypatch.setattr(cfg_mod, "get_app_data_dir", lambda: tmp_path)
    monkeypatch.setattr(db_mod, "get_app_data_dir", lambda: tmp_path)
    app = _ensure_qapp()

    from netspeed.app import NetSpeedController

    ctrl = NetSpeedController(app, start_minimized=True)
    assert ctrl.main_window.isVisible() is False

    # Taskbar display toggle OFF -> ON
    ctrl.settings.set("taskbar_enabled", False)
    assert ctrl.taskbar_display.isVisible() is False
    ctrl.settings.set("taskbar_enabled", True)
    assert ctrl.taskbar_display.isVisible() is True

    # Pause & Resume
    ctrl._toggle_pause()
    assert ctrl.monitor.is_paused() is True
    ctrl._toggle_pause()
    assert ctrl.monitor.is_paused() is False

    # Full App Reset
    ctrl.settings.set("theme", "light")
    ctrl.db.record_sample(1000, 1000, 100.0, 100.0, flush_interval_sec=0.0)
    ctrl._perform_full_reset()
    assert ctrl.settings.get("theme") == "dark"
    assert ctrl.db.get_total_usage().total_bytes == 0

    ctrl.shutdown()
