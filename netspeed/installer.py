"""Windows Installer / Uninstaller integration (Apps & Features registration)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from . import __app_name__, __version__
from .config import get_app_data_dir
from .win_integration import set_startup_enabled

UNINSTALL_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\NetSpeedMonitor"


def get_install_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return Path(local_app) / "Programs" / "NetSpeedMonitor"


def get_installed_exe_path() -> Path:
    return get_install_dir() / "NetSpeedMonitor.exe"


def _shortcut_paths() -> list[Path]:
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    userprofile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    return [
        Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "NetSpeed Monitor.lnk",
        Path(userprofile) / "Desktop" / "NetSpeed Monitor.lnk",
    ]


def _create_shortcut(lnk_path: Path, target_exe: Path) -> None:
    lnk_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = (
        f'$ws = New-Object -ComObject WScript.Shell; '
        f'$sc = $ws.CreateShortcut("{lnk_path}"); '
        f'$sc.TargetPath = "{target_exe}"; '
        f'$sc.WorkingDirectory = "{target_exe.parent}"; '
        f'$sc.IconLocation = "{target_exe},0"; '
        f'$sc.Save()'
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _register_uninstall_entry(installed_exe: Path) -> None:
    if sys.platform != "win32":
        return
    import winreg

    size_kb = max(1, installed_exe.stat().st_size // 1024) if installed_exe.exists() else 58000
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_PATH) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, __app_name__)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, __version__)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, __app_name__)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(installed_exe))
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(installed_exe.parent))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{installed_exe}" --uninstall')
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def _unregister_uninstall_entry() -> None:
    if sys.platform != "win32":
        return
    import winreg

    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_PATH)
    except FileNotFoundError:
        pass
    except OSError:
        pass


def is_installed() -> bool:
    if sys.platform != "win32":
        return True
    if not get_installed_exe_path().exists():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_PATH, 0, winreg.KEY_READ):
            return True
    except OSError:
        return False


def install_application(source_exe: Path) -> Path:
    """Install NetSpeedMonitor.exe to LocalAppData\\Programs, register in Installed Apps, and create shortcuts."""
    dest_dir = get_install_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_exe = get_installed_exe_path()

    if source_exe.resolve() != dest_exe.resolve():
        shutil.copy2(source_exe, dest_exe)

    for lnk in _shortcut_paths():
        _create_shortcut(lnk, dest_exe)

    _register_uninstall_entry(dest_exe)
    # Register startup minimized so taskbar display starts on boot automatically
    set_startup_enabled(True, minimized=True)
    return dest_exe


def ensure_installed_flow(icon: QIcon) -> str:
    """If running frozen from outside the install dir and not yet installed, prompt to install.

    Returns:
        'run' to continue launching normally, or 'exit' if installed & relaunched or cancelled.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return "run"

    current_exe = Path(sys.executable).resolve()
    installed_exe = get_installed_exe_path().resolve()
    if current_exe == installed_exe or is_installed():
        return "run"

    dlg = QDialog()
    dlg.setWindowTitle(f"{__app_name__} Setup")
    dlg.setWindowIcon(icon)
    dlg.setFixedWidth(440)

    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(12)

    title = QLabel(f"Install {__app_name__} v{__version__}")
    title.setStyleSheet("font-size: 16px; font-weight: 700;")
    lay.addWidget(title)

    info = QLabel(
        "NetSpeed Monitor is not installed yet.\n\n"
        f"Installing will copy the app to:\n{get_install_dir()}\n\n"
        "• Registers in Windows Installed Apps (with Uninstall support)\n"
        "• Adds Start Menu & Desktop shortcuts\n"
        "• Starts the Taskbar Speed & Graph Display automatically at boot"
    )
    info.setWordWrap(True)
    lay.addWidget(info)

    btn_row = QHBoxLayout()
    btn_install = QPushButton("Install && Launch")
    btn_install.setDefault(True)
    btn_install.setStyleSheet("background-color: #0284C7; color: white; padding: 7px 14px; font-weight: 600;")
    btn_portable = QPushButton("Run Once")
    btn_cancel = QPushButton("Cancel")

    choice = {"action": "exit"}

    def _on_install() -> None:
        try:
            dest = install_application(current_exe)
            subprocess.Popen([str(dest)], close_fds=True)
            choice["action"] = "exit"
            dlg.accept()
        except Exception as exc:
            QMessageBox.critical(dlg, "Installation Failed", f"Could not install:\n{exc}")

    def _on_portable() -> None:
        choice["action"] = "run"
        dlg.accept()

    btn_install.clicked.connect(_on_install)
    btn_portable.clicked.connect(_on_portable)
    btn_cancel.clicked.connect(dlg.reject)

    btn_row.addStretch()
    btn_row.addWidget(btn_cancel)
    btn_row.addWidget(btn_portable)
    btn_row.addWidget(btn_install)
    lay.addLayout(btn_row)

    dlg.exec()
    return choice["action"]


def run_uninstall_flow(icon: QIcon) -> int:
    """Uninstall NetSpeed Monitor cleanly from Windows Installed Apps."""
    msg = QMessageBox()
    msg.setWindowTitle(f"Uninstall {__app_name__}")
    msg.setWindowIcon(icon)
    msg.setText(f"Are you sure you want to uninstall {__app_name__}?")
    cb = QCheckBox("Also delete saved settings and usage history")
    msg.setCheckBox(cb)
    msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    msg.setDefaultButton(QMessageBox.StandardButton.No)

    if msg.exec() != QMessageBox.StandardButton.Yes:
        return 0

    set_startup_enabled(False, minimized=True)
    _unregister_uninstall_entry()
    for lnk in _shortcut_paths():
        try:
            if lnk.exists():
                lnk.unlink()
        except OSError:
            pass

    if cb.isChecked():
        try:
            shutil.rmtree(get_app_data_dir(), ignore_errors=True)
        except OSError:
            pass

    install_dir = get_install_dir()
    if install_dir.exists():
        # Terminate any running instance and clean install folder after exit
        subprocess.Popen(
            [
                "cmd",
                "/c",
                f'timeout /t 2 /nobreak >nul & taskkill /F /IM NetSpeedMonitor.exe >nul 2>&1 & rmdir /s /q "{install_dir}"',
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    QMessageBox.information(
        None,
        f"{__app_name__} Uninstalled",
        f"{__app_name__} has been removed from your computer.",
    )
    return 0
