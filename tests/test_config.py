"""Tests for persistent SettingsManager."""

from pathlib import Path

from netspeed.config import DEFAULT_SETTINGS, SettingsManager


def test_settings_persistence_roundtrip(tmp_path: Path) -> None:
    cfg_file = tmp_path / "settings.json"
    s1 = SettingsManager(settings_path=cfg_file)
    assert s1.get("taskbar_enabled") is True
    assert s1.get("taskbar_position") == "right"

    s1.set("taskbar_enabled", False)
    s1.update_many({"taskbar_position": "left", "theme": "light"})

    s2 = SettingsManager(settings_path=cfg_file)
    assert s2.get("taskbar_enabled") is False
    assert s2.get("taskbar_position") == "left"
    assert s2.get("theme") == "light"


def test_settings_corrupt_file_falls_back(tmp_path: Path) -> None:
    cfg_file = tmp_path / "settings.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")

    s = SettingsManager(settings_path=cfg_file)
    assert s.get("theme") == DEFAULT_SETTINGS["theme"]
    assert s.get("taskbar_enabled") == DEFAULT_SETTINGS["taskbar_enabled"]
