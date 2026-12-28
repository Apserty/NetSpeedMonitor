"""Main application window with Windows 11-inspired navigation sidebar."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import __app_name__, __version__
from .config import SettingsManager
from .database import StatsDatabase
from .theme import ThemePalette, build_stylesheet
from .views.about_view import AboutView
from .views.activity_view import NetworkActivityView
from .views.dashboard_view import DashboardView
from .views.history_view import UsageHistoryView
from .views.live_monitor_view import LiveMonitorView
from .views.settings_view import SettingsView


class MainWindow(QMainWindow):
    """Main window hosting sidebar navigation and all 6 application views."""

    minimized_to_tray = Signal()

    NAV_ITEMS = [
        ("dashboard", "Dashboard"),
        ("live", "Live Monitor"),
        ("activity", "Network Activity"),
        ("history", "Usage History"),
        ("settings", "Settings"),
        ("about", "About"),
    ]

    def __init__(
        self,
        icon: QIcon,
        settings: SettingsManager,
        db: StatsDatabase,
        palette: ThemePalette,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._db = db
        self._palette = palette
        self._force_quit = False
        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_indices: dict[str, int] = {}

        self.setWindowTitle(__app_name__)
        self.setWindowIcon(icon)
        self.resize(1120, 740)
        self.setMinimumSize(920, 620)

        central = QWidget()
        root_lay = QHBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(215)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(12, 16, 12, 14)
        sb_lay.setSpacing(6)

        brand_title = QLabel(__app_name__)
        brand_title.setObjectName("SectionTitle")
        brand_sub = QLabel(f"v{__version__} • Private & Local")
        brand_sub.setObjectName("MutedLabel")
        sb_lay.addWidget(brand_title)
        sb_lay.addWidget(brand_sub)
        sb_lay.addSpacing(14)

        self._stack = QStackedWidget()

        self.dashboard_view = DashboardView(settings, palette)
        self.live_view = LiveMonitorView(settings, palette)
        self.activity_view = NetworkActivityView(settings)
        self.history_view = UsageHistoryView(settings, db, palette)
        self.settings_view = SettingsView(settings)
        self.about_view = AboutView(settings, db)

        pages = [
            ("dashboard", self.dashboard_view),
            ("live", self.live_view),
            ("activity", self.activity_view),
            ("history", self.history_view),
            ("settings", self.settings_view),
            ("about", self.about_view),
        ]

        for key, widget in pages:
            idx = self._stack.addWidget(widget)
            self._page_indices[key] = idx

        for key, label in self.NAV_ITEMS:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.navigate_to(k))
            self._nav_buttons[key] = btn
            sb_lay.addWidget(btn)

        sb_lay.addStretch()

        self._status_footer = QLabel("● Monitoring Active")
        self._status_footer.setObjectName("MutedLabel")
        sb_lay.addWidget(self._status_footer)

        root_lay.addWidget(sidebar)
        root_lay.addWidget(self._stack, 1)
        self.setCentralWidget(central)

        self.navigate_to("dashboard")
        self.apply_theme(palette)

    def navigate_to(self, key: str) -> None:
        if key not in self._page_indices:
            return
        self._stack.setCurrentIndex(self._page_indices[key])
        for k, btn in self._nav_buttons.items():
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if key == "history":
            self.history_view.refresh()

    def set_monitoring_status(self, active: bool, paused: bool) -> None:
        if paused:
            self._status_footer.setText("● Monitoring Paused")
            self._status_footer.setStyleSheet(f"color: {self._palette.warning};")
        elif active:
            self._status_footer.setText("● Monitoring Active")
            self._status_footer.setStyleSheet(f"color: {self._palette.success};")
        else:
            self._status_footer.setText("● Monitoring Disabled")
            self._status_footer.setStyleSheet(f"color: {self._palette.text_muted};")

    def apply_theme(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.setStyleSheet(build_stylesheet(palette))
        self.dashboard_view.apply_theme(palette)
        self.live_view.apply_theme(palette)
        self.history_view.apply_theme(palette)

    def prepare_force_quit(self) -> None:
        self._force_quit = True

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._force_quit:
            event.accept()
            return
        # Minimize to system tray instead of terminating
        event.ignore()
        self.hide()
        self.minimized_to_tray.emit()
