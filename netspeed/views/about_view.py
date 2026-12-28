"""About & Privacy view."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from .. import __app_name__, __version__
from ..config import SettingsManager
from ..database import StatsDatabase


class AboutView(QWidget):
    """Displays application version, architecture, storage paths, and privacy guarantees."""

    def __init__(self, settings: SettingsManager, db: StatsDatabase, parent=None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        title = QLabel(f"About {__app_name__}")
        title.setObjectName("PageTitle")
        root.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        ver = QLabel(f"{__app_name__} v{__version__}")
        ver.setObjectName("SectionTitle")
        lay.addWidget(ver)

        desc = QLabel(
            "A lightweight, private, offline-first Windows network monitoring application "
            "combining live taskbar speed display, a customizable floating mini monitor, "
            "real-time bandwidth graphing, safe per-process connection inspection, and "
            "local SQLite historical usage tracking."
        )
        desc.setWordWrap(True)
        lay.addWidget(desc)

        priv_title = QLabel("Privacy & Reliability Guarantees")
        priv_title.setObjectName("SectionTitle")
        lay.addWidget(priv_title)

        priv = QLabel(
            "• 100% offline — zero telemetry, zero analytics, zero external requests.\n"
            "• No advertisements, subscriptions, or account sign-ins.\n"
            "• No kernel drivers or invasive packet interception.\n"
            "• All settings and usage statistics remain strictly on your device."
        )
        priv.setWordWrap(True)
        lay.addWidget(priv)

        paths_title = QLabel("Local Data Locations")
        paths_title.setObjectName("SectionTitle")
        lay.addWidget(paths_title)

        paths = QLabel(
            f"Settings: {settings.path}\n"
            f"Statistics DB: {db.path}"
        )
        paths.setObjectName("MutedLabel")
        paths.setWordWrap(True)
        lay.addWidget(paths)

        root.addWidget(card)
        root.addStretch()
