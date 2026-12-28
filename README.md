# NetSpeed Monitor

A lightweight, private, offline-first Windows 10/11 (64-bit) network monitoring application built with Python 3.12+, PySide6, PyQtGraph, psutil, and SQLite.

## Features

- **Taskbar Speed Display**: Compact live download/upload speed overlay docked near the Windows system tray and clock (`↓ 2.45 MB/s ↑ 125 KB/s`), with customizable colors and units.
- **Floating Mini Monitor**: Translucent, rounded, always-on-top desktop overlay with optional mini live sparkline graph, draggable & lockable position, resizable dimensions, adjustable transparency and font size, and instant **ON / OFF** toggle.
- **Network Dashboard**: Live download/upload/peak speeds, combined throughput, connection & adapter status (Wi-Fi/Ethernet, link speed, IP), adapter switcher, real-time PyQtGraph bandwidth chart (`30s`, `1m`, `5m`, `15m`, `1h`), and Today / Weekly / Monthly usage totals.
- **Network Activity (Optional)**: Safe, non-invasive per-process and active socket inspection using documented Windows/psutil APIs (no kernel drivers, no packet interception).
- **Usage History & CSV Export**: Hourly, Daily, Weekly, and Monthly charts & tables stored locally in SQLite with one-click CSV export.
- **System Tray**: Minimize-to-tray on close, quick toggles for Floating Monitor & Taskbar Display, Pause/Resume Monitoring, and clean Exit.
- **100% Private**: Works completely offline with zero ads, zero telemetry, and zero external requests.

## Running from Source

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Generate the application icon and launch:
   ```powershell
   python scripts\generate_icon.py
   python main.py
   ```

## Building Standalone `NetSpeedMonitor.exe`

```powershell
python build.py
```

The standalone executable will be created at `dist\NetSpeedMonitor.exe`.

## Installation & Uninstallation

### Installation
1. Copy `dist\NetSpeedMonitor.exe` to a permanent folder (for example, `C:\Program Files\NetSpeedMonitor\` or `%LOCALAPPDATA%\Programs\NetSpeedMonitor\`).
2. Run `NetSpeedMonitor.exe`.
3. Optionally enable **Start with Windows** in the Dashboard or Settings.

### Uninstallation
1. Disable **Start with Windows** in Settings (or delete the `NetSpeedMonitor` value under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).
2. Right-click the NetSpeed Monitor system tray icon and click **Exit**.
3. Delete `NetSpeedMonitor.exe`.
4. (Optional) Remove local settings and statistics by deleting `%LOCALAPPDATA%\NetSpeedMonitor\`.
