"""Modern Windows 11-inspired animated toggle switch."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QAbstractButton


class ToggleSwitch(QAbstractButton):
    """Crisp pill-shaped ON/OFF toggle switch."""

    toggled_changed = Signal(bool)

    def __init__(self, checked: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(48, 26)
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumb_offset", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.toggled.connect(self._on_toggled)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    thumb_offset = Property(float, _get_offset, _set_offset)

    def _on_toggled(self, state: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if state else 0.0)
        self._anim.start()
        self.toggled_changed.emit(state)

    def setCheckedSilent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.blockSignals(False)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        radius = h / 2.0

        if self.isChecked():
            track_color = QColor("#22C55E") if self.isEnabled() else QColor("#475569")
        else:
            track_color = QColor("#475569") if self.isEnabled() else QColor("#334155")

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)

        margin = 3.0
        thumb_d = h - 2 * margin
        x_min = margin
        x_max = w - margin - thumb_d
        thumb_x = x_min + (x_max - x_min) * self._offset

        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(thumb_x, margin, thumb_d, thumb_d))
        painter.end()
