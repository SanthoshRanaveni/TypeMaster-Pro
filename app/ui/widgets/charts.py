"""Lightweight QPainter line chart widget for WPM and accuracy history."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.ui.styles import ThemePalette, get_palette


class LineChartWidget(QWidget):
    """Smooth line chart rendering numeric series with gridlines and labels."""

    def __init__(
        self,
        title: str,
        unit: str = "",
        line_color: str | None = None,
        y_min: float | None = 0.0,
        y_max: float | None = None,
        palette: ThemePalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.custom_line_color = line_color
        self.y_min = y_min
        self.y_max = y_max
        self.palette = palette or get_palette("dark")
        self.values: list[float] = []
        self.labels: list[str] = []

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(200)

    def set_palette(self, palette: ThemePalette) -> None:
        self.palette = palette
        self.update()

    def set_series(self, values: list[float], labels: list[str] | None = None) -> None:
        self.values = [float(v) for v in values]
        self.labels = labels or [str(i + 1) for i in range(len(self.values))]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = self.palette
        w = float(self.width())
        h = float(self.height())

        # Card background
        painter.setPen(QPen(QColor(p.border), 1.0))
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 12, 12)

        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.setPen(QColor(p.text_primary))
        painter.drawText(QRectF(16, 10, w - 32, 24), Qt.AlignmentFlag.AlignLeft, self.title)

        if not self.values:
            painter.setFont(QFont("Segoe UI", 10))
            painter.setPen(QColor(p.text_muted))
            painter.drawText(
                QRectF(16, 36, w - 32, h - 48),
                Qt.AlignmentFlag.AlignCenter,
                "Complete lessons or tests to populate this chart.",
            )
            return

        left_pad = 48.0
        right_pad = 20.0
        top_pad = 42.0
        bottom_pad = 28.0
        plot_w = max(40.0, w - left_pad - right_pad)
        plot_h = max(40.0, h - top_pad - bottom_pad)

        lo = self.y_min if self.y_min is not None else min(self.values) * 0.9
        hi = self.y_max if self.y_max is not None else max(max(self.values) * 1.15, lo + 10.0)
        if hi <= lo:
            hi = lo + 10.0

        # Gridlines (4 horizontal lines)
        painter.setFont(QFont("Segoe UI", 8))
        for step in range(5):
            frac = step / 4.0
            y = top_pad + plot_h * (1.0 - frac)
            val = lo + (hi - lo) * frac
            painter.setPen(QPen(QColor(p.border), 1.0, Qt.PenStyle.DashLine))
            painter.drawLine(int(left_pad), int(y), int(left_pad + plot_w), int(y))
            painter.setPen(QColor(p.text_muted))
            painter.drawText(
                QRectF(4, y - 9, left_pad - 10, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{val:.0f}{self.unit}",
            )

        # Compute points
        n = len(self.values)
        pts: list[QPointF] = []
        for idx, val in enumerate(self.values):
            x = left_pad + (plot_w * 0.5 if n == 1 else (idx / (n - 1)) * plot_w)
            norm = max(0.0, min(1.0, (val - lo) / (hi - lo)))
            y = top_pad + plot_h * (1.0 - norm)
            pts.append(QPointF(x, y))

        col = QColor(self.custom_line_color or p.accent)

        # Soft vertical gradient area fill under curve
        if len(pts) >= 2:
            fill_path = QPainterPath()
            fill_path.moveTo(pts[0].x(), top_pad + plot_h)
            for pt in pts:
                fill_path.lineTo(pt)
            fill_path.lineTo(pts[-1].x(), top_pad + plot_h)
            fill_path.closeSubpath()
            grad = QLinearGradient(0, top_pad, 0, top_pad + plot_h)
            top_col = QColor(col)
            top_col.setAlpha(95)
            bot_col = QColor(col)
            bot_col.setAlpha(0)
            grad.setColorAt(0.0, top_col)
            grad.setColorAt(1.0, bot_col)
            painter.fillPath(fill_path, grad)

            line_path = QPainterPath(pts[0])
            for pt in pts[1:]:
                line_path.lineTo(pt)
            painter.setPen(QPen(col, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(line_path)

        # Data points with soft halo
        halo_col = QColor(col)
        halo_col.setAlpha(60)
        for pt in pts:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo_col)
            painter.drawEllipse(pt, 7.0, 7.0)
            painter.setPen(QPen(QColor(p.bg_card), 1.6))
            painter.setBrush(col)
            painter.drawEllipse(pt, 4.0, 4.0)

        # Latest value pill badge top-right
        latest = self.values[-1]
        badge_rect = QRectF(w - 134, 9, 118, 22)
        badge_bg = QColor(col)
        badge_bg.setAlpha(35)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(badge_bg)
        painter.drawRoundedRect(badge_rect, 11, 11)
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(col)
        painter.drawText(
            badge_rect,
            Qt.AlignmentFlag.AlignCenter,
            f"Latest: {latest:.1f}{self.unit}",
        )
