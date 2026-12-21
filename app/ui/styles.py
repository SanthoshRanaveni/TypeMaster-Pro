"""Modern theme palettes and Qt stylesheet definitions for TypeMaster Pro."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """Color tokens used across QSS and custom QPainter widgets."""

    name: str
    is_dark: bool
    bg_app: str
    bg_sidebar: str
    bg_card: str
    bg_surface: str
    bg_input: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_secondary: str
    correct_fg: str
    correct_bg: str
    error_fg: str
    error_bg: str
    caret: str
    warning: str
    gold: str


THEMES: dict[str, ThemePalette] = {
    "dark": ThemePalette(
        name="Midnight Studio",
        is_dark=True,
        bg_app="#0B0F17",
        bg_sidebar="#0F1521",
        bg_card="#151D2C",
        bg_surface="#1C2638",
        bg_input="#0E1420",
        border="#25324A",
        text_primary="#F1F5F9",
        text_secondary="#94A3B8",
        text_muted="#64748B",
        accent="#6366F1",
        accent_hover="#818CF8",
        accent_soft="#1E2547",
        accent_secondary="#38BDF8",
        correct_fg="#34D399",
        correct_bg="transparent",
        error_fg="#FB7185",
        error_bg="#3F1A28",
        caret="#FBBF24",
        warning="#F59E0B",
        gold="#FBBF24",
    ),
    "light": ThemePalette(
        name="Crisp Studio",
        is_dark=False,
        bg_app="#F1F5F9",
        bg_sidebar="#FFFFFF",
        bg_card="#FFFFFF",
        bg_surface="#F8FAFC",
        bg_input="#F8FAFC",
        border="#E2E8F0",
        text_primary="#0F172A",
        text_secondary="#475569",
        text_muted="#94A3B8",
        accent="#4F46E5",
        accent_hover="#4338CA",
        accent_soft="#EEF2FF",
        accent_secondary="#0EA5E9",
        correct_fg="#059669",
        correct_bg="transparent",
        error_fg="#E11D48",
        error_bg="#FFE4E6",
        caret="#4F46E5",
        warning="#D97706",
        gold="#D97706",
    ),
    "colorblind_dark": ThemePalette(
        name="Colorblind Safe (Dark)",
        is_dark=True,
        bg_app="#0B1018",
        bg_sidebar="#101723",
        bg_card="#162030",
        bg_surface="#1E2B40",
        bg_input="#0E141F",
        border="#2B3B54",
        text_primary="#F8FAFC",
        text_secondary="#A8B8CC",
        text_muted="#6E829B",
        accent="#38BDF8",
        accent_hover="#7DD3FC",
        accent_soft="#15324B",
        accent_secondary="#56B4E9",
        correct_fg="#56B4E9",
        correct_bg="transparent",
        error_fg="#E69F00",
        error_bg="#3D2907",
        caret="#F0E442",
        warning="#E69F00",
        gold="#F0E442",
    ),
    "colorblind_light": ThemePalette(
        name="Colorblind Safe (Light)",
        is_dark=False,
        bg_app="#F2F6FA",
        bg_sidebar="#FFFFFF",
        bg_card="#FFFFFF",
        bg_surface="#F5F8FC",
        bg_input="#F8FAFC",
        border="#D5E0EC",
        text_primary="#0F172A",
        text_secondary="#475569",
        text_muted="#7E8FA4",
        accent="#0072B2",
        accent_hover="#005A8D",
        accent_soft="#E0F2FE",
        accent_secondary="#009E73",
        correct_fg="#0072B2",
        correct_bg="transparent",
        error_fg="#D55E00",
        error_bg="#FFEDD5",
        caret="#0072B2",
        warning="#D55E00",
        gold="#E69F00",
    ),
}


def get_palette(theme_key: str, colorblind: bool = False) -> ThemePalette:
    """Resolve active ThemePalette from theme mode and colorblind flag."""
    base = "light" if theme_key == "light" else "dark"
    if colorblind:
        return THEMES[f"colorblind_{base}"]
    return THEMES[base]


def build_stylesheet(palette: ThemePalette, ui_font_size: int = 13) -> str:
    """Generate cohesive modern QSS from the given palette."""
    p = palette
    hero_grad = (
        f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {p.accent_soft}, stop:0.55 {p.bg_card}, stop:1 {p.bg_surface})"
        if p.is_dark
        else f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {p.accent_soft}, stop:0.6 #FFFFFF, stop:1 {p.bg_surface})"
    )
    primary_grad = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.accent}, stop:1 {p.accent_secondary})"
    primary_hover = f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.accent_hover}, stop:1 {p.accent})"

    return f"""
    QMainWindow, QDialog {{
        background-color: {p.bg_app};
        color: {p.text_primary};
    }}
    QWidget {{
        color: {p.text_primary};
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        font-size: {ui_font_size}px;
    }}
    QFrame#Sidebar {{
        background-color: {p.bg_sidebar};
        border-right: 1px solid {p.border};
    }}
    QLabel#BrandTitle {{
        font-size: 17px;
        font-weight: 800;
        color: {p.text_primary};
        letter-spacing: 0.2px;
    }}
    QLabel#BrandSubtitle {{
        font-size: 10px;
        font-weight: 700;
        color: {p.accent_secondary};
        letter-spacing: 1.1px;
        text-transform: uppercase;
    }}
    QPushButton#NavButton {{
        background-color: transparent;
        color: {p.text_secondary};
        border: 1px solid transparent;
        border-left: 3px solid transparent;
        border-radius: 10px;
        padding: 10px 14px;
        text-align: left;
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#NavButton:hover {{
        background-color: {p.bg_surface};
        color: {p.text_primary};
    }}
    QPushButton#NavButton[active="true"] {{
        background-color: {p.accent_soft};
        color: {p.accent_hover if p.is_dark else p.accent};
        border: 1px solid {p.border};
        border-left: 3px solid {p.accent};
        font-weight: 700;
    }}
    QPushButton#ProfilePill {{
        background-color: {p.bg_surface};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 12px;
        padding: 10px 12px;
        text-align: left;
        font-weight: 600;
    }}
    QPushButton#ProfilePill:hover {{
        border-color: {p.accent};
        background-color: {p.accent_soft};
    }}
    QFrame#Card {{
        background-color: {p.bg_card};
        border: 1px solid {p.border};
        border-radius: 14px;
    }}
    QFrame#HeroCard {{
        background: {hero_grad};
        border: 1px solid {p.border};
        border-radius: 16px;
    }}
    QFrame#SurfaceCard {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}
    QLabel#PageTitle {{
        font-size: 24px;
        font-weight: 800;
        color: {p.text_primary};
        letter-spacing: -0.3px;
    }}
    QLabel#SectionTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {p.text_primary};
    }}
    QLabel#MutedLabel {{
        color: {p.text_secondary};
        font-size: 12px;
    }}
    QLabel#PillBadge {{
        background-color: {p.accent_soft};
        color: {p.accent_hover if p.is_dark else p.accent};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 4px 10px;
        font-size: 11px;
        font-weight: 700;
    }}
    QLabel#MetricValue {{
        font-size: 23px;
        font-weight: 800;
        color: {p.text_primary};
    }}
    QLabel#MetricLabel {{
        font-size: 10px;
        font-weight: 700;
        color: {p.text_muted};
        letter-spacing: 0.8px;
        text-transform: uppercase;
    }}
    QPushButton {{
        background-color: {p.bg_surface};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 8px 15px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        border-color: {p.accent};
        background-color: {p.accent_soft};
    }}
    QPushButton:pressed {{
        padding-top: 9px;
        padding-bottom: 7px;
    }}
    QPushButton:disabled {{
        color: {p.text_muted};
        background-color: {p.bg_app};
        border-color: {p.border};
    }}
    QPushButton#PrimaryButton {{
        background: {primary_grad};
        color: #FFFFFF;
        border: none;
        font-weight: 700;
        padding: 9px 18px;
    }}
    QPushButton#PrimaryButton:hover {{
        background: {primary_hover};
    }}
    QComboBox, QSpinBox, QLineEdit, QPlainTextEdit, QTextEdit {{
        background-color: {p.bg_input};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 7px 11px;
    }}
    QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
        border-color: {p.text_muted};
    }}
    QComboBox:focus, QSpinBox:focus, QLineEdit:focus, QPlainTextEdit:focus {{
        border: 1.5px solid {p.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.bg_card};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 8px;
        selection-background-color: {p.accent_soft};
        selection-color: {p.text_primary};
        padding: 4px;
    }}
    QCheckBox {{
        spacing: 8px;
        color: {p.text_primary};
        font-weight: 500;
    }}
    QSlider::groove:horizontal {{
        height: 6px;
        background: {p.bg_surface};
        border-radius: 3px;
    }}
    QSlider::sub-page:horizontal {{
        background: {primary_grad};
        border-radius: 3px;
    }}
    QSlider::handle:horizontal {{
        background: #FFFFFF;
        border: 2px solid {p.accent};
        width: 16px;
        height: 16px;
        margin: -6px 0;
        border-radius: 9px;
    }}
    QProgressBar {{
        background-color: {p.bg_surface};
        border: 1px solid {p.border};
        border-radius: 6px;
        height: 10px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background: {primary_grad};
        border-radius: 5px;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QTabWidget::pane {{
        border: 1px solid {p.border};
        border-radius: 14px;
        background: {p.bg_card};
        top: -1px;
    }}
    QTabBar::tab {{
        background: {p.bg_surface};
        color: {p.text_secondary};
        border: 1px solid {p.border};
        padding: 9px 18px;
        border-top-left-radius: 10px;
        border-top-right-radius: 10px;
        margin-right: 6px;
        font-weight: 600;
    }}
    QTabBar::tab:hover {{
        color: {p.text_primary};
    }}
    QTabBar::tab:selected {{
        background: {primary_grad};
        color: #FFFFFF;
        border-color: transparent;
        font-weight: 700;
    }}
    QTableWidget {{
        background-color: {p.bg_card};
        alternate-background-color: {p.bg_surface};
        gridline-color: {p.border};
        border: 1px solid {p.border};
        border-radius: 10px;
    }}
    QHeaderView::section {{
        background-color: {p.bg_surface};
        color: {p.text_secondary};
        padding: 8px 12px;
        border: none;
        border-bottom: 1px solid {p.border};
        font-weight: 700;
        font-size: 11px;
        text-transform: uppercase;
    }}
    QStatusBar {{
        background-color: {p.bg_sidebar};
        color: {p.text_secondary};
        border-top: 1px solid {p.border};
    }}
    """
