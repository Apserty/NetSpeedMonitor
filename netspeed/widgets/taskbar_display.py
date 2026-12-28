"""Taskbar Speed Display - compact live speed & graph overlay on the Windows taskbar."""

from __future__ import annotations

from collections import deque

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QContextMenuEvent,
    QFont,
    QFontMetrics,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from ..config import SettingsManager
from ..formatting import format_speed
from ..win_integration import (
    attach_owner_to_taskbar,
    bring_to_topmost,
    get_taskbar_geometry,
    get_taskbar_hwnd,
    get_taskbar_left_anchor,
    is_fullscreen_app_active,
)


class TaskbarSpeedDisplay(QWidget):
    """Compact taskbar display showing live upload/download speeds and mini graph."""

    open_dashboard_requested = Signal()
    open_settings_requested = Signal()
    disable_requested = Signal()

    def __init__(self, settings: SettingsManager, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._rx_bps = 0.0
        self._tx_bps = 0.0
        self._dl_history: deque[float] = deque(maxlen=48)
        self._ul_history: deque[float] = deque(maxlen=48)
        self._dragging = False
        self._drag_moved = False
        self._drag_start_global = QPoint()
        self._drag_start_x = 0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._keepalive_timer = QTimer(self)
        self._keepalive_timer.setInterval(200)
        self._keepalive_timer.timeout.connect(self._keep_above_taskbar)
        self._keepalive_timer.start()

        self.apply_settings()

    def apply_settings(self) -> None:
        font_pt = int(self._settings.get("taskbar_font_size", 9))
        font = QFont("Segoe UI", font_pt, QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        text_col_w = fm.horizontalAdvance("▲ 999.9 MB/s") + 6
        graph_w = 78
        meter_w = 8
        total_w = max(168, text_col_w + graph_w + meter_w + 10)

        tb = get_taskbar_geometry()
        screen = QApplication.primaryScreen()
        dpr = (screen.devicePixelRatio() if screen else 1.0) or 1.0
        tb_h = 38
        if tb and tb.edge in (1, 3):
            tb_h = max(30, min(46, int((tb.taskbar_bottom - tb.taskbar_top) / dpr) - 4))
        self.setFixedSize(total_w, tb_h)
        self.reposition()
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        tray_hwnd = get_taskbar_hwnd()
        if tray_hwnd:
            attach_owner_to_taskbar(int(self.winId()), tray_hwnd)
        self.reposition()
        bring_to_topmost(int(self.winId()))

    def _keep_above_taskbar(self) -> None:
        if not bool(self._settings.get("taskbar_enabled", True)):
            return
        if is_fullscreen_app_active():
            if self.isVisible():
                self.hide()
            return
        if not self.isVisible():
            self.show()
        if not self._dragging:
            self.reposition()
        bring_to_topmost(int(self.winId()))

    def update_speed(self, rx_bps: float, tx_bps: float) -> None:
        self._rx_bps = max(0.0, float(rx_bps))
        self._tx_bps = max(0.0, float(tx_bps))
        self._dl_history.append(self._rx_bps)
        self._ul_history.append(self._tx_bps)
        if self.isVisible():
            self.update()

    def reposition(self) -> None:
        """Position on the Windows taskbar (custom dragged X, or left/right preset)."""
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        dpr = screen.devicePixelRatio() or 1.0
        tb = get_taskbar_geometry()
        tray_hwnd = get_taskbar_hwnd()
        pos_side = str(self._settings.get("taskbar_position", "right")).lower()
        custom_x = self._settings.get("taskbar_custom_x")

        if tb is None:
            g = screen.geometry()
            x = (
                int(custom_x)
                if isinstance(custom_x, int)
                else (g.left() + 12 if pos_side == "left" else g.right() - self.width() - 220)
            )
            y = g.bottom() - self.height() - 4
            self.move(x, y)
            return

        tb_left = int(tb.taskbar_left / dpr)
        tb_top = int(tb.taskbar_top / dpr)
        tb_right = int(tb.taskbar_right / dpr)
        tb_bottom = int(tb.taskbar_bottom / dpr)
        tray_left = int(tb.tray_left / dpr)

        tb_h = max(30, tb_bottom - tb_top)
        if tb.edge in (1, 3):  # Horizontal taskbar (bottom or top)
            if isinstance(custom_x, int):
                target_x = max(tb_left + 4, min(tb_right - self.width() - 4, custom_x))
            elif pos_side == "left":
                anchor_phys = get_taskbar_left_anchor(tray_hwnd, tb.taskbar_left) if tray_hwnd else tb.taskbar_left + 12
                target_x = int(anchor_phys / dpr)
            else:
                target_x = max(tb_left + 8, tray_left - self.width() - 2)
            target_y = tb_top + max(0, (tb_h - self.height()) // 2)
        else:  # Vertical taskbar
            target_x = max(tb_left, tb_right - self.width() - 4)
            target_y = (
                tb_top + 8
                if pos_side == "left"
                else max(tb_top + 4, int(tb.tray_top / dpr) - self.height() - 6)
            )

        if self.x() != target_x or self.y() != target_y:
            self.move(target_x, target_y)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Seamless transparent taskbar hit-target (no popup card border)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 1))
        painter.drawRect(0, 0, self.width(), self.height())

        unit_mode = str(self._settings.get("speed_unit", "auto"))
        ul_text = f"▲ {format_speed(self._tx_bps, unit_mode)}"  # type: ignore[arg-type]
        dl_text = f"▼ {format_speed(self._rx_bps, unit_mode)}"  # type: ignore[arg-type]

        dl_color = QColor(str(self._settings.get("taskbar_download_color", "#F97316")))
        ul_color = QColor(str(self._settings.get("taskbar_upload_color", "#FACC15")))

        font_pt = int(self._settings.get("taskbar_font_size", 9))
        font = QFont("Segoe UI", font_pt, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_w = max(72, fm.horizontalAdvance("▲ 999.9 MB/s") + 4)

        half_h = self.height() // 2
        ul_rect = QRect(4, 1, text_w, half_h)
        dl_rect = QRect(4, half_h - 1, text_w, half_h)

        painter.setPen(ul_color)
        painter.drawText(ul_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, ul_text)
        painter.setPen(dl_color)
        painter.drawText(dl_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, dl_text)

        # Mini live graph + vertical activity bar on the right
        meter_w = 5
        meter_pad = 4
        gx = float(text_w + 6)
        gy = 4.0
        gw = float(max(30, self.width() - int(gx) - meter_w - meter_pad * 2 - 4))
        gh = float(max(14, self.height() - 8))

        peak = max(
            max(self._dl_history, default=0.0),
            max(self._ul_history, default=0.0),
            10240.0,
        )

        if len(self._dl_history) >= 2:
            self._draw_area_line(painter, self._dl_history, gx, gy, gw, gh, peak, dl_color)
            self._draw_area_line(painter, self._ul_history, gx, gy, gw, gh, peak, ul_color)
        else:
            painter.setPen(QPen(QColor(dl_color.red(), dl_color.green(), dl_color.blue(), 120), 1.0))
            painter.drawLine(QPointF(gx, gy + gh), QPointF(gx + gw, gy + gh))

        # Far-right vertical instantaneous activity bar
        bar_x = self.width() - meter_w - meter_pad
        current_ratio = min(1.0, max(self._rx_bps, self._tx_bps) / peak)
        bar_h = max(2.0, current_ratio * gh)
        bar_color = dl_color if self._rx_bps >= self._tx_bps else ul_color
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(bar_color.red(), bar_color.green(), bar_color.blue(), 60))
        painter.drawRect(QRectF(bar_x, gy, meter_w, gh))
        painter.setBrush(bar_color)
        painter.drawRect(QRectF(bar_x, gy + gh - bar_h, meter_w, bar_h))

        painter.end()

    @staticmethod
    def _draw_area_line(
        painter: QPainter,
        values: deque[float],
        gx: float,
        gy: float,
        gw: float,
        gh: float,
        peak: float,
        color: QColor,
    ) -> None:
        n = len(values)
        if n < 2:
            return
        line_path = QPainterPath()
        fill_path = QPainterPath()
        step_x = gw / max(1, n - 1)
        base_y = gy + gh

        for idx, val in enumerate(values):
            x = gx + idx * step_x
            ratio = min(1.0, max(0.0, val / peak))
            y = base_y - (ratio * (gh - 1.5))
            if idx == 0:
                line_path.moveTo(x, y)
                fill_path.moveTo(x, base_y)
                fill_path.lineTo(x, y)
            else:
                line_path.lineTo(x, y)
                fill_path.lineTo(x, y)

        fill_path.lineTo(gx + (n - 1) * step_x, base_y)
        fill_path.closeSubpath()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), 65))
        painter.drawPath(fill_path)

        painter.setPen(QPen(color, 1.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(line_path)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if not bool(self._settings.get("taskbar_locked", False)):
                self._dragging = True
                self._drag_moved = False
                self._drag_start_global = event.globalPosition().toPoint()
                self._drag_start_x = self.x()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging:
            dx = event.globalPosition().toPoint().x() - self._drag_start_global.x()
            if abs(dx) > 4:
                self._drag_moved = True
            self.move(self._drag_start_x + dx, self.y())
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._dragging:
                self._dragging = False
                if self._drag_moved:
                    self._settings.set("taskbar_custom_x", self.x())
                else:
                    self.open_dashboard_requested.emit()
            else:
                self.open_dashboard_requested.emit()
            event.accept()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        menu = QMenu(self)
        pos_side = str(self._settings.get("taskbar_position", "right")).lower()
        locked = bool(self._settings.get("taskbar_locked", False))
        cur_font = int(self._settings.get("taskbar_font_size", 9))
        cur_unit = str(self._settings.get("speed_unit", "auto"))

        act_open = menu.addAction("Open Dashboard")
        act_settings = menu.addAction("Taskbar Settings...")
        menu.addSeparator()

        act_left = menu.addAction("Snap to Left of Taskbar")
        act_left.setCheckable(True)
        act_left.setChecked(pos_side == "left" and self._settings.get("taskbar_custom_x") is None)

        act_right = menu.addAction("Snap to Right of Taskbar")
        act_right.setCheckable(True)
        act_right.setChecked(pos_side == "right" and self._settings.get("taskbar_custom_x") is None)

        act_lock = menu.addAction("Unlock Position" if locked else "Lock Position")
        menu.addSeparator()

        font_menu = menu.addMenu("Font Size")
        font_actions = {}
        for pt in (8, 9, 10, 11, 12):
            a = font_menu.addAction(f"{pt} pt")
            a.setCheckable(True)
            a.setChecked(cur_font == pt)
            font_actions[a] = pt

        unit_menu = menu.addMenu("Speed Units")
        unit_actions = {}
        for label, mode in (("Auto (KB/s & MB/s)", "auto"), ("Always KB/s", "kbps"), ("Always MB/s", "mbps")):
            a = unit_menu.addAction(label)
            a.setCheckable(True)
            a.setChecked(cur_unit == mode)
            unit_actions[a] = mode

        menu.addSeparator()
        act_disable = menu.addAction("Disable Taskbar Display")

        chosen = menu.exec(event.globalPos())
        if chosen == act_open:
            self.open_dashboard_requested.emit()
        elif chosen == act_settings:
            self.open_settings_requested.emit()
        elif chosen == act_left:
            self._settings.update_many({"taskbar_custom_x": None, "taskbar_position": "left"})
            self.reposition()
        elif chosen == act_right:
            self._settings.update_many({"taskbar_custom_x": None, "taskbar_position": "right"})
            self.reposition()
        elif chosen == act_lock:
            self._settings.set("taskbar_locked", not locked)
        elif chosen in font_actions:
            self._settings.set("taskbar_font_size", font_actions[chosen])
        elif chosen in unit_actions:
            self._settings.set("speed_unit", unit_actions[chosen])
        elif chosen == act_disable:
            self.disable_requested.emit()
