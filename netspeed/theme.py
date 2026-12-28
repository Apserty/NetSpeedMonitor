"""Windows 11-inspired Dark and Light themes and color tokens."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg_window: str
    bg_sidebar: str
    bg_card: str
    bg_card_alt: str
    bg_input: str
    bg_hover: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    download: str
    upload: str
    success: str
    warning: str
    danger: str


DARK_PALETTE = ThemePalette(
    name="dark",
    bg_window="#0F172A",
    bg_sidebar="#111827",
    bg_card="#1E293B",
    bg_card_alt="#162032",
    bg_input="#0F172A",
    bg_hover="#273549",
    border="#334155",
    text_primary="#F8FAFC",
    text_secondary="#CBD5E1",
    text_muted="#94A3B8",
    accent="#38BDF8",
    accent_hover="#0EA5E9",
    download="#22C55E",
    upload="#F97316",
    success="#22C55E",
    warning="#F59E0B",
    danger="#EF4444",
)

LIGHT_PALETTE = ThemePalette(
    name="light",
    bg_window="#F1F5F9",
    bg_sidebar="#FFFFFF",
    bg_card="#FFFFFF",
    bg_card_alt="#F8FAFC",
    bg_input="#FFFFFF",
    bg_hover="#E2E8F0",
    border="#CBD5E1",
    text_primary="#0F172A",
    text_secondary="#334155",
    text_muted="#64748B",
    accent="#0284C7",
    accent_hover="#0369A1",
    download="#16A34A",
    upload="#EA580C",
    success="#16A34A",
    warning="#D97706",
    danger="#DC2626",
)


def get_palette(theme_name: str) -> ThemePalette:
    return LIGHT_PALETTE if theme_name == "light" else DARK_PALETTE


def build_stylesheet(p: ThemePalette) -> str:
    """Return a complete QSS stylesheet for the main application."""
    return f"""
    QMainWindow, QWidget {{
        background-color: {p.bg_window};
        color: {p.text_primary};
        font-family: "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}
    QFrame#Sidebar {{
        background-color: {p.bg_sidebar};
        border-right: 1px solid {p.border};
    }}
    QPushButton#NavButton {{
        background-color: transparent;
        color: {p.text_secondary};
        border: none;
        border-radius: 8px;
        padding: 10px 14px;
        text-align: left;
        font-size: 13px;
        font-weight: 500;
    }}
    QPushButton#NavButton:hover {{
        background-color: {p.bg_hover};
        color: {p.text_primary};
    }}
    QPushButton#NavButton[active="true"] {{
        background-color: {p.bg_hover};
        color: {p.accent};
        font-weight: 600;
        border-left: 3px solid {p.accent};
    }}
    QFrame#Card, QFrame#HeroCard {{
        background-color: {p.bg_card};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}
    QFrame#HighlightCard {{
        background-color: {p.bg_card};
        border: 1px solid {p.accent};
        border-radius: 12px;
    }}
    QLabel#PageTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {p.text_primary};
        background: transparent;
    }}
    QLabel#SectionTitle {{
        font-size: 14px;
        font-weight: 600;
        color: {p.text_primary};
        background: transparent;
    }}
    QLabel#MutedLabel {{
        color: {p.text_muted};
        font-size: 12px;
        background: transparent;
    }}
    QLabel#CardMetric {{
        font-size: 22px;
        font-weight: 700;
        background: transparent;
    }}
    QPushButton {{
        background-color: {p.bg_card_alt};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 7px;
        padding: 6px 14px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {p.bg_hover};
    }}
    QPushButton#PrimaryButton {{
        background-color: {p.accent};
        color: #FFFFFF;
        border: none;
        font-weight: 600;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p.accent_hover};
    }}
    QPushButton#RangeButton {{
        background-color: transparent;
        border: 1px solid {p.border};
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        color: {p.text_secondary};
    }}
    QPushButton#RangeButton[selected="true"] {{
        background-color: {p.accent};
        border-color: {p.accent};
        color: #FFFFFF;
        font-weight: 600;
    }}
    QComboBox, QSpinBox, QLineEdit {{
        background-color: {p.bg_input};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 7px;
        padding: 5px 10px;
        min-height: 22px;
    }}
    QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
        border-color: {p.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border};
        selection-background-color: {p.accent};
    }}
    QTableWidget {{
        background-color: {p.bg_card};
        alternate-background-color: {p.bg_card_alt};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        gridline-color: {p.border};
        selection-background-color: {p.bg_hover};
    }}
    QHeaderView::section {{
        background-color: {p.bg_card_alt};
        color: {p.text_secondary};
        border: none;
        border-bottom: 1px solid {p.border};
        padding: 7px 10px;
        font-weight: 600;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QSlider::groove:horizontal {{
        height: 6px;
        background: {p.border};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: {p.accent};
        width: 16px;
        height: 16px;
        margin: -5px 0;
        border-radius: 8px;
    }}
    QTabWidget::pane {{
        border: 1px solid {p.border};
        border-radius: 8px;
        background: {p.bg_card};
    }}
    QTabBar::tab {{
        background: transparent;
        color: {p.text_secondary};
        padding: 8px 16px;
        border-bottom: 2px solid transparent;
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        color: {p.accent};
        border-bottom: 2px solid {p.accent};
        font-weight: 600;
    }}
    """
