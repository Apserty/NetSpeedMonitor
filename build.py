"""Build standalone NetSpeedMonitor.exe using PyInstaller."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent
    icon_script = root / "scripts" / "generate_icon.py"
    subprocess.check_call([sys.executable, str(icon_script)], cwd=str(root))

    icon_path = root / "assets" / "icon.ico"
    assets_dir = root / "assets"
    main_py = root / "main.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "NetSpeedMonitor",
        "--icon",
        str(icon_path),
        "--add-data",
        f"{assets_dir};assets",
        # Exclude unused heavy Qt modules to keep NetSpeedMonitor.exe lightweight
        "--exclude-module",
        "PySide6.QtWebEngineCore",
        "--exclude-module",
        "PySide6.QtWebEngineWidgets",
        "--exclude-module",
        "PySide6.QtWebEngineQuick",
        "--exclude-module",
        "PySide6.Qt3DCore",
        "--exclude-module",
        "PySide6.Qt3DRender",
        "--exclude-module",
        "PySide6.QtQuick",
        "--exclude-module",
        "PySide6.QtQml",
        "--exclude-module",
        "PySide6.QtMultimedia",
        "--exclude-module",
        "tkinter",
        str(main_py),
    ]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(root))


if __name__ == "__main__":
    sys.exit(main())
