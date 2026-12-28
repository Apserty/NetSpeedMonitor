"""Windows-specific integrations: startup registry, taskbar geometry, and theme detection."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

APP_RUN_KEY_NAME = "NetSpeedMonitor"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass(frozen=True)
class TaskbarGeometry:
    """Screen coordinates (in physical pixels) of the Windows taskbar and tray area."""

    taskbar_left: int
    taskbar_top: int
    taskbar_right: int
    taskbar_bottom: int
    tray_left: int
    tray_top: int
    tray_right: int
    tray_bottom: int
    edge: int  # 0=left, 1=top, 2=right, 3=bottom


def _get_launch_command(minimized: bool = False) -> str:
    """Return the exact command line to register in Windows Run."""
    if getattr(sys, "frozen", False):
        exe = f'"{sys.executable}"'
        return f"{exe} --minimized" if minimized else exe

    python_exe = Path(sys.executable)
    pythonw = python_exe.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else python_exe)
    main_script = str(Path(__file__).resolve().parent.parent / "main.py")
    cmd = f'"{runner}" "{main_script}"'
    return f"{cmd} --minimized" if minimized else cmd


def is_startup_enabled() -> bool:
    """Check whether NetSpeedMonitor is registered in HKCU Run."""
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_RUN_KEY_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_startup_enabled(enabled: bool, minimized: bool = False) -> bool:
    """Enable or disable automatic startup with Windows via HKCU Run (no admin required)."""
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key, APP_RUN_KEY_NAME, 0, winreg.REG_SZ, _get_launch_command(minimized)
                )
            else:
                try:
                    winreg.DeleteValue(key, APP_RUN_KEY_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_windows_dark_mode() -> bool:
    """Return True if Windows AppsUseLightTheme is 0 (dark mode)."""
    if sys.platform != "win32":
        return True
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            0,
            winreg.KEY_READ,
        ) as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return int(val) == 0
    except OSError:
        return True


class _APPBARDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uCallbackMessage", wintypes.UINT),
        ("uEdge", wintypes.UINT),
        ("rc", wintypes.RECT),
        ("lParam", wintypes.LPARAM),
    ]


def get_taskbar_geometry() -> TaskbarGeometry | None:
    """Query Windows for the primary taskbar and TrayNotifyWnd bounding rectangles."""
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        tray_hwnd = user32.FindWindowW("Shell_TrayWnd", None)
        if not tray_hwnd:
            return None

        abd = _APPBARDATA()
        abd.cbSize = ctypes.sizeof(_APPBARDATA)
        abd.hWnd = tray_hwnd
        ABM_GETTASKBARPOS = 0x00000005
        res = shell32.SHAppBarMessage(ABM_GETTASKBARPOS, ctypes.byref(abd))

        tb_rect = wintypes.RECT()
        if res:
            tb_rect = abd.rc
            edge = int(abd.uEdge)
        else:
            user32.GetWindowRect(tray_hwnd, ctypes.byref(tb_rect))
            edge = 3  # bottom

        notify_hwnd = user32.FindWindowExW(tray_hwnd, None, "TrayNotifyWnd", None)
        notify_rect = wintypes.RECT()
        if notify_hwnd and user32.GetWindowRect(notify_hwnd, ctypes.byref(notify_rect)):
            pass
        else:
            notify_rect.left = max(tb_rect.left, tb_rect.right - 220)
            notify_rect.top = tb_rect.top
            notify_rect.right = tb_rect.right
            notify_rect.bottom = tb_rect.bottom

        return TaskbarGeometry(
            taskbar_left=int(tb_rect.left),
            taskbar_top=int(tb_rect.top),
            taskbar_right=int(tb_rect.right),
            taskbar_bottom=int(tb_rect.bottom),
            tray_left=int(notify_rect.left),
            tray_top=int(notify_rect.top),
            tray_right=int(notify_rect.right),
            tray_bottom=int(notify_rect.bottom),
            edge=edge,
        )
    except Exception:
        return None


def get_taskbar_hwnd() -> int | None:
    """Return the HWND of Shell_TrayWnd if present."""
    if sys.platform != "win32":
        return None
    try:
        hwnd = ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None)
        return int(hwnd) if hwnd else None
    except Exception:
        return None


def get_taskbar_left_anchor(tray_hwnd: int, tb_left: int) -> int:
    """Find a clean left-side x coordinate (in physical pixels) inside the taskbar."""
    if sys.platform != "win32":
        return tb_left + 12
    try:
        user32 = ctypes.windll.user32
        start_hwnd = user32.FindWindowExW(tray_hwnd, None, "Start", None)
        if start_hwnd:
            sr = wintypes.RECT()
            if user32.GetWindowRect(start_hwnd, ctypes.byref(sr)):
                if (sr.left - tb_left) < 60:
                    return int(sr.right) + 8
    except Exception:
        pass
    return tb_left + 12


def attach_owner_to_taskbar(widget_hwnd: int, tray_hwnd: int) -> None:
    """Set Shell_TrayWnd as the Win32 owner of widget_hwnd so DWM keeps it above the taskbar."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        GWLP_HWNDPARENT = -8
        if hasattr(user32, "SetWindowLongPtrW"):
            fn = user32.SetWindowLongPtrW
            fn.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
            fn.restype = ctypes.c_ssize_t
            fn(widget_hwnd, GWLP_HWNDPARENT, int(tray_hwnd))
        else:
            user32.SetWindowLongW(widget_hwnd, GWLP_HWNDPARENT, int(tray_hwnd))
    except Exception:
        pass


def bring_to_topmost(widget_hwnd: int) -> None:
    """Keep a taskbar overlay directly above Shell_TrayWnd without flashing or stealing focus."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        tray_hwnd = user32.FindWindowW("Shell_TrayWnd", None)
        if tray_hwnd:
            attach_owner_to_taskbar(widget_hwnd, tray_hwnd)

            # Walk up the z-order from widget_hwnd; if Shell_TrayWnd is above it, re-promote.
            GW_HWNDPREV = 3
            cur = user32.GetWindow(widget_hwnd, GW_HWNDPREV)
            behind_taskbar = False
            steps = 0
            while cur and steps < 512:
                if int(cur) == int(tray_hwnd):
                    behind_taskbar = True
                    break
                cur = user32.GetWindow(cur, GW_HWNDPREV)
                steps += 1
            if not behind_taskbar:
                return

        HWND_TOPMOST = -1
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOACTIVATE = 0x0010
        SWP_SHOWWINDOW = 0x0040
        flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
        user32.SetWindowPos(widget_hwnd, HWND_TOPMOST, 0, 0, 0, 0, flags)
    except Exception:
        pass


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def is_fullscreen_app_active() -> bool:
    """Return True only if the foreground window covers the entire monitor (true fullscreen, not maximized)."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        fg = user32.GetForegroundWindow()
        if not fg:
            return False
        tray = user32.FindWindowW("Shell_TrayWnd", None)
        if fg == tray:
            return False
        cls_buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(fg, cls_buf, 64)
        if cls_buf.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return False

        fg_rect = wintypes.RECT()
        if not user32.GetWindowRect(fg, ctypes.byref(fg_rect)):
            return False

        MONITOR_DEFAULTTONEAREST = 2
        hmon = user32.MonitorFromWindow(fg, MONITOR_DEFAULTTONEAREST)
        if not hmon:
            return False
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            return False

        # True fullscreen covers the entire monitor including the taskbar area (rcMonitor),
        # whereas a maximized window stops at rcWork.
        m = mi.rcMonitor
        return (
            fg_rect.left <= m.left
            and fg_rect.top <= m.top
            and fg_rect.right >= m.right
            and fg_rect.bottom >= m.bottom
        )
    except Exception:
        return False
