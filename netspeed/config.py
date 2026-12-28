"""Application configuration and persistent settings management."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal


def get_app_data_dir() -> Path:
    """Return the local application data directory, creating it if needed."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = Path(base) / "NetSpeedMonitor"
    path.mkdir(parents=True, exist_ok=True)
    return path


DEFAULT_SETTINGS: dict[str, Any] = {
    # Display
    "theme": "dark",  # "dark" | "light"
    "speed_unit": "auto",  # "auto" | "kbps" | "mbps"
    "refresh_interval_ms": 1000,  # 500, 1000, 2000
    "download_color": "#22C55E",
    "upload_color": "#F97316",
    # Taskbar Speed Display
    "taskbar_enabled": True,
    "taskbar_position": "right",  # "left" | "right"
    "taskbar_custom_x": None,  # Optional user-dragged X position on taskbar
    "taskbar_locked": False,
    "taskbar_download_color": "#F97316",
    "taskbar_upload_color": "#FACC15",
    "taskbar_font_size": 9,
    # Monitoring
    "selected_adapter": "All Adapters",
    "monitoring_enabled": True,
    "activity_monitoring_enabled": True,
    "graph_time_range_sec": 60,  # 30, 60, 300, 900, 3600
    # Startup
    "start_with_windows": True,
    "launch_minimized": True,
    # Boot tracking (used to clear network activity on system restart)
    "last_boot_time": 0.0,
}


class SettingsManager(QObject):
    """Thread-safe, signal-emitting JSON settings store."""

    setting_changed = Signal(str, object)
    settings_reloaded = Signal()

    def __init__(self, settings_path: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._path = settings_path or (get_app_data_dir() / "settings.json")
        self._data: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> None:
        """Load settings from disk, merging with defaults."""
        merged = copy.deepcopy(DEFAULT_SETTINGS)
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for key, val in raw.items():
                        if key in merged:
                            merged[key] = val
            except Exception:
                # Corrupted settings file should not crash the app; fall back to defaults.
                pass
        self._data = merged
        self.settings_reloaded.emit()

    def save(self) -> None:
        """Atomically persist settings to disk."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        os.replace(tmp_path, self._path)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, DEFAULT_SETTINGS.get(key, default))

    def set(self, key: str, value: Any, save_now: bool = True) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        if save_now:
            self.save()
        self.setting_changed.emit(key, value)

    def update_many(self, updates: dict[str, Any], save_now: bool = True) -> None:
        changed: list[tuple[str, Any]] = []
        for key, value in updates.items():
            if self._data.get(key) != value:
                self._data[key] = value
                changed.append((key, value))
        if changed:
            if save_now:
                self.save()
            for key, value in changed:
                self.setting_changed.emit(key, value)

    def reset_defaults(self) -> None:
        self._data = copy.deepcopy(DEFAULT_SETTINGS)
        self.save()
        self.settings_reloaded.emit()

    def all(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)
