"""Usage History view - Hourly, Daily, Weekly, Monthly graphs, stats, and CSV export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import SettingsManager
from ..database import StatsDatabase, UsageBucket
from ..formatting import format_bytes
from ..theme import ThemePalette
from ..widgets.graphs import HistoryBarChart


class UsageHistoryView(QWidget):
    """Historical network usage view with period tabs, bar chart, table, and CSV export."""

    PERIODS = [
        ("Hourly (24h)", "hourly"),
        ("Daily (14d)", "daily"),
        ("Weekly (8w)", "weekly"),
        ("Monthly (12m)", "monthly"),
    ]

    def __init__(
        self, settings: SettingsManager, db: StatsDatabase, palette: ThemePalette, parent=None
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._db = db
        self._palette = palette
        self._current_period = "daily"
        self._current_buckets: list[UsageBucket] = []
        self._period_buttons: dict[str, QPushButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Usage History")
        title.setObjectName("PageTitle")
        sub = QLabel("Locally stored SQLite bandwidth statistics")
        sub.setObjectName("MutedLabel")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        hdr.addLayout(title_col)
        hdr.addStretch()

        for label, key in self.PERIODS:
            btn = QPushButton(label)
            btn.setObjectName("RangeButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("selected", key == self._current_period)
            btn.clicked.connect(lambda _=False, k=key: self._select_period(k))
            self._period_buttons[key] = btn
            hdr.addWidget(btn)

        hdr.addSpacing(8)
        btn_export = QPushButton("Export CSV")
        btn_export.setObjectName("PrimaryButton")
        btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export.clicked.connect(self._export_csv)
        hdr.addWidget(btn_export)
        root.addLayout(hdr)

        # Period summary KPI cards
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self._dl_lbl = self._make_card(kpi_grid, 0, "PERIOD DOWNLOAD")
        self._ul_lbl = self._make_card(kpi_grid, 1, "PERIOD UPLOAD")
        self._tot_lbl = self._make_card(kpi_grid, 2, "PERIOD TOTAL")
        root.addLayout(kpi_grid)

        # Bar Chart card
        chart_card = QFrame()
        chart_card.setObjectName("Card")
        chart_lay = QVBoxLayout(chart_card)
        chart_lay.setContentsMargins(14, 12, 14, 12)
        self._chart = HistoryBarChart(palette)
        self._chart.setMinimumHeight(230)
        chart_lay.addWidget(self._chart)
        root.addWidget(chart_card, 1)

        # Breakdown table
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["Period", "Download", "Upload", "Total"])
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setMaximumHeight(210)
        root.addWidget(self._table)

        self.apply_theme(palette)
        self.refresh()

    @staticmethod
    def _make_card(grid: QGridLayout, col: int, title: str) -> QLabel:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        t = QLabel(title)
        t.setObjectName("MutedLabel")
        v = QLabel("0 B")
        v.setObjectName("CardMetric")
        lay.addWidget(t)
        lay.addWidget(v)
        grid.addWidget(card, 0, col)
        return v

    def _select_period(self, key: str) -> None:
        self._current_period = key
        for k, btn in self._period_buttons.items():
            btn.setProperty("selected", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.refresh()

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        dl_c = str(self._settings.get("download_color", palette.download))
        ul_c = str(self._settings.get("upload_color", palette.upload))
        self._dl_lbl.setStyleSheet(f"color: {dl_c};")
        self._ul_lbl.setStyleSheet(f"color: {ul_c};")
        self._tot_lbl.setStyleSheet(f"color: {palette.accent};")
        self._chart.apply_theme(palette, dl_c, ul_c)

    def refresh(self) -> None:
        if self._current_period == "hourly":
            buckets = self._db.get_hourly_series(24)
        elif self._current_period == "daily":
            buckets = self._db.get_daily_series(14)
        elif self._current_period == "weekly":
            buckets = self._db.get_weekly_series(8)
        else:
            buckets = self._db.get_monthly_series(12)

        self._current_buckets = buckets
        dl_sum = sum(b.download_bytes for b in buckets)
        ul_sum = sum(b.upload_bytes for b in buckets)
        self._dl_lbl.setText(format_bytes(dl_sum))
        self._ul_lbl.setText(format_bytes(ul_sum))
        self._tot_lbl.setText(format_bytes(dl_sum + ul_sum))

        self._chart.set_buckets(buckets)

        # Populate table newest-first
        rev = list(reversed(buckets))
        self._table.setRowCount(len(rev))
        for r, b in enumerate(rev):
            self._table.setItem(r, 0, QTableWidgetItem(f"{b.label} ({b.period_start})"))
            self._table.setItem(r, 1, QTableWidgetItem(format_bytes(b.download_bytes)))
            self._table.setItem(r, 2, QTableWidgetItem(format_bytes(b.upload_bytes)))
            self._table.setItem(r, 3, QTableWidgetItem(format_bytes(b.download_bytes + b.upload_bytes)))

    def _export_csv(self) -> None:
        default_name = f"netspeed_{self._current_period}_usage.csv"
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Export Usage History to CSV",
            default_name,
            "CSV Files (*.csv);;All Files (*.*)",
        )
        if not path_str:
            return
        try:
            count = self._db.export_csv(Path(path_str), self._current_buckets)
            QMessageBox.information(
                self,
                "Export Complete",
                f"Exported {count} rows to:\n{path_str}",
            )
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not write CSV:\n{exc}")
