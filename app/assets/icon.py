"""Programmatic application icon generator for window and PyInstaller .ico."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap


def create_app_pixmap(size: int = 128) -> QPixmap:
    """Render a crisp TypeMaster Pro keycap icon pixmap."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    pad = size * 0.08
    outer = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    painter.setPen(QPen(QColor("#38BDF8"), max(2.0, size * 0.03)))
    painter.setBrush(QColor("#141B24"))
    painter.drawRoundedRect(outer, size * 0.20, size * 0.20)

    inner = QRectF(size * 0.17, size * 0.15, size * 0.66, size * 0.64)
    painter.setPen(QPen(QColor("#4F8CFF"), max(1.5, size * 0.02)))
    painter.setBrush(QColor("#1E293B"))
    painter.drawRoundedRect(inner, size * 0.14, size * 0.14)

    painter.setPen(QColor("#FBBF24"))
    font = QFont("Segoe UI", max(8, int(size * 0.34)), QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(inner, Qt.AlignmentFlag.AlignCenter, "T")

    # Home-key tactile bump bar
    bw = size * 0.26
    by = inner.bottom() - size * 0.08
    painter.setPen(QPen(QColor("#34D399"), max(2.0, size * 0.035)))
    painter.drawLine(int(inner.center().x() - bw / 2), int(by), int(inner.center().x() + bw / 2), int(by))

    painter.end()
    return pm


def create_app_icon() -> QIcon:
    """Create a multi-size QIcon for the desktop window."""
    icon = QIcon()
    for sz in (32, 64, 128, 256):
        icon.addPixmap(create_app_pixmap(sz))
    return icon


def ensure_ico_file(output_path: Path) -> Path:
    """Save a Windows .ico file for PyInstaller packaging."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pm = create_app_pixmap(256)
    pm.save(str(output_path), "ICO")
    return output_path
