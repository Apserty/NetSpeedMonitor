"""Efficient real-time and historical graphs built on PyQtGraph."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..database import UsageBucket
from ..formatting import format_bytes, format_speed
from ..theme import ThemePalette


class _SpeedAxisItem(pg.AxisItem):
    """Formats Y-axis ticks as KB/s or MB/s."""

    def tickStrings(self, values, scale, spacing):
        return [format_speed(v, "auto") for v in values]


class _TimeOffsetAxisItem(pg.AxisItem):
    """Formats X-axis as relative time offsets (e.g. -60s, -30s, Now)."""

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            sec = int(round(v))
            if sec == 0:
                out.append("Now")
            elif abs(sec) >= 60:
                mins = abs(sec) // 60
                rem = abs(sec) % 60
                out.append(f"-{mins}m{rem:02d}s" if rem else f"-{mins}m")
            else:
                out.append(f"{sec}s")
        return out


class LiveBandwidthGraph(QWidget):
    """Smooth real-time download (green) & upload (orange) bandwidth graph."""

    def __init__(self, palette: ThemePalette, parent=None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._dl_color = palette.download
        self._ul_color = palette.upload
        self._time_range_sec = 60

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._plot = pg.PlotWidget(
            axisItems={
                "left": _SpeedAxisItem(orientation="left"),
                "bottom": _TimeOffsetAxisItem(orientation="bottom"),
            }
        )
        self._plot.setMenuEnabled(False)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.hideButtons()
        self._plot.showGrid(x=True, y=True, alpha=0.18)
        self._plot.getPlotItem().setContentsMargins(6, 10, 12, 6)

        self._dl_curve = self._plot.plot([], [], name="Download")
        self._ul_curve = self._plot.plot([], [], name="Upload")
        self.apply_theme(palette, self._dl_color, self._ul_color)
        layout.addWidget(self._plot)

    def set_time_range(self, seconds: int) -> None:
        self._time_range_sec = max(10, int(seconds))
        self._plot.setXRange(-self._time_range_sec, 0, padding=0.01)

    def apply_theme(self, palette: ThemePalette, dl_color: str, ul_color: str) -> None:
        self._palette = palette
        self._dl_color = dl_color
        self._ul_color = ul_color

        self._plot.setBackground(palette.bg_card)
        axis_pen = pg.mkPen(color=palette.border, width=1)
        text_color = QColor(palette.text_muted)
        for axis_name in ("left", "bottom"):
            ax = self._plot.getAxis(axis_name)
            ax.setPen(axis_pen)
            ax.setTextPen(text_color)

        dl_q = QColor(dl_color)
        dl_fill = QColor(dl_q.red(), dl_q.green(), dl_q.blue(), 45)
        self._dl_curve.setPen(pg.mkPen(color=dl_q, width=2.2))
        self._dl_curve.setBrush(pg.mkBrush(dl_fill))
        self._dl_curve.setFillLevel(0)

        ul_q = QColor(ul_color)
        ul_fill = QColor(ul_q.red(), ul_q.green(), ul_q.blue(), 35)
        self._ul_curve.setPen(pg.mkPen(color=ul_q, width=2.0))
        self._ul_curve.setBrush(pg.mkBrush(ul_fill))
        self._ul_curve.setFillLevel(0)

    def update_data(self, samples: list[tuple[float, float, float]], now_ts: float) -> None:
        """Update curves from (timestamp, rx_bps, tx_bps) samples."""
        if not samples:
            self._dl_curve.setData([], [])
            self._ul_curve.setData([], [])
            self._plot.setXRange(-self._time_range_sec, 0, padding=0.01)
            self._plot.setYRange(0, 1024 * 100, padding=0.05)
            return

        xs = [max(-self._time_range_sec, ts - now_ts) for ts, _, _ in samples]
        dls = [rx for _, rx, _ in samples]
        uls = [tx for _, _, tx in samples]

        self._dl_curve.setData(xs, dls)
        self._ul_curve.setData(xs, uls)
        self._plot.setXRange(-self._time_range_sec, 0, padding=0.01)
        peak = max(max(dls, default=0.0), max(uls, default=0.0), 1024.0 * 10.0)
        self._plot.setYRange(0, peak * 1.15, padding=0.0)


class _BytesAxisItem(pg.AxisItem):
    def tickStrings(self, values, scale, spacing):
        return [format_bytes(max(0, v)) for v in values]


class HistoryBarChart(QWidget):
    """Grouped bar chart for Hourly, Daily, Weekly, and Monthly usage."""

    def __init__(self, palette: ThemePalette, parent=None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._dl_color = palette.download
        self._ul_color = palette.upload

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._x_axis = pg.AxisItem(orientation="bottom")
        self._plot = pg.PlotWidget(
            axisItems={
                "left": _BytesAxisItem(orientation="left"),
                "bottom": self._x_axis,
            }
        )
        self._plot.setMenuEnabled(False)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.hideButtons()
        self._plot.showGrid(x=False, y=True, alpha=0.18)

        self._dl_bars = pg.BarGraphItem(x=[], height=[], width=0.35, brush=self._dl_color)
        self._ul_bars = pg.BarGraphItem(x=[], height=[], width=0.35, brush=self._ul_color)
        self._plot.addItem(self._dl_bars)
        self._plot.addItem(self._ul_bars)

        self.apply_theme(palette, self._dl_color, self._ul_color)
        layout.addWidget(self._plot)

    def apply_theme(self, palette: ThemePalette, dl_color: str, ul_color: str) -> None:
        self._palette = palette
        self._dl_color = dl_color
        self._ul_color = ul_color
        self._plot.setBackground(palette.bg_card)

        axis_pen = pg.mkPen(color=palette.border, width=1)
        text_color = QColor(palette.text_muted)
        for axis_name in ("left", "bottom"):
            ax = self._plot.getAxis(axis_name)
            ax.setPen(axis_pen)
            ax.setTextPen(text_color)

        self._dl_bars.setOpts(brush=pg.mkBrush(dl_color), pen=pg.mkPen(None))
        self._ul_bars.setOpts(brush=pg.mkBrush(ul_color), pen=pg.mkPen(None))

    def set_buckets(self, buckets: list[UsageBucket]) -> None:
        if not buckets:
            self._dl_bars.setOpts(x=[], height=[])
            self._ul_bars.setOpts(x=[], height=[])
            return

        xs_dl = [i - 0.19 for i in range(len(buckets))]
        xs_ul = [i + 0.19 for i in range(len(buckets))]
        h_dl = [b.download_bytes for b in buckets]
        h_ul = [b.upload_bytes for b in buckets]

        self._dl_bars.setOpts(x=xs_dl, height=h_dl)
        self._ul_bars.setOpts(x=xs_ul, height=h_ul)

        step = max(1, len(buckets) // 10)
        ticks = [(i, buckets[i].label) for i in range(0, len(buckets), step)]
        self._x_axis.setTicks([ticks])

        self._plot.setXRange(-0.7, len(buckets) - 0.3, padding=0.02)
        peak = max(max(h_dl, default=0), max(h_ul, default=0), 1024)
        self._plot.setYRange(0, peak * 1.15, padding=0.0)
