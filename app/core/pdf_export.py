"""Vector PDF certificate renderer using Qt QPdfWriter and QPainter."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen


def render_certificate(
    painter: QPainter,
    rect: QRectF,
    recipient_name: str,
    net_wpm: float,
    gross_wpm: float,
    accuracy: float,
    duration_label: str,
    date_label: str,
    test_type: str = "Typing Speed Test",
) -> None:
    """Paint the certificate layout onto any QPainter (PDF writer or preview widget)."""
    w = rect.width()
    h = rect.height()

    # Cream/ivory parchment background
    painter.fillRect(rect, QColor("#FAF8F2"))

    # Outer & inner decorative borders
    margin = min(w, h) * 0.045
    outer_rect = QRectF(margin, margin, w - 2 * margin, h - 2 * margin)
    inner_rect = QRectF(margin + 10, margin + 10, w - 2 * (margin + 10), h - 2 * (margin + 10))

    painter.setPen(QPen(QColor("#1E3A5F"), 4.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(outer_rect)

    painter.setPen(QPen(QColor("#C89B3C"), 1.8))
    painter.drawRect(inner_rect)

    scale = w / 1000.0
    def fnt(family: str, size: float, bold: bool = False, italic: bool = False) -> QFont:
        f = QFont(family)
        f.setPointSizeF(max(7.0, size * scale))
        f.setBold(bold)
        f.setItalic(italic)
        return f

    # Header
    painter.setPen(QColor("#C89B3C"))
    painter.setFont(fnt("Segoe UI", 12, bold=True))
    painter.drawText(
        QRectF(0, h * 0.12, w, h * 0.06),
        Qt.AlignmentFlag.AlignCenter,
        "TYPEMASTER PRO  •  OFFICIAL ACHIEVEMENT",
    )

    painter.setPen(QColor("#1E3A5F"))
    painter.setFont(fnt("Georgia", 30, bold=True))
    painter.drawText(
        QRectF(0, h * 0.18, w, h * 0.10),
        Qt.AlignmentFlag.AlignCenter,
        "Certificate of Typing Proficiency",
    )

    painter.setPen(QColor("#475569"))
    painter.setFont(fnt("Segoe UI", 12))
    painter.drawText(
        QRectF(0, h * 0.30, w, h * 0.05),
        Qt.AlignmentFlag.AlignCenter,
        "This certifies that",
    )

    # Recipient Name
    painter.setPen(QColor("#0F172A"))
    painter.setFont(fnt("Georgia", 28, bold=True, italic=True))
    painter.drawText(
        QRectF(w * 0.1, h * 0.36, w * 0.8, h * 0.10),
        Qt.AlignmentFlag.AlignCenter,
        recipient_name,
    )

    # Divider under name
    painter.setPen(QPen(QColor("#C89B3C"), 1.5))
    painter.drawLine(int(w * 0.25), int(h * 0.47), int(w * 0.75), int(h * 0.47))

    painter.setPen(QColor("#334155"))
    painter.setFont(fnt("Segoe UI", 12))
    painter.drawText(
        QRectF(w * 0.12, h * 0.50, w * 0.76, h * 0.07),
        Qt.AlignmentFlag.AlignCenter,
        f"has successfully completed the {test_type} ({duration_label}) with verified results:",
    )

    # Metric boxes
    box_y = h * 0.60
    box_h = h * 0.15
    box_w = w * 0.22
    gap = w * 0.04
    start_x = (w - (box_w * 3 + gap * 2)) / 2.0
    metrics = [
        ("NET SPEED", f"{net_wpm:.1f} WPM", f"Gross: {gross_wpm:.1f} WPM"),
        ("ACCURACY", f"{accuracy:.1f}%", "Verified Precision"),
        ("DURATION", duration_label, f"Date: {date_label}"),
    ]
    for idx, (lbl, val, sub) in enumerate(metrics):
        bx = start_x + idx * (box_w + gap)
        b_rect = QRectF(bx, box_y, box_w, box_h)
        painter.setPen(QPen(QColor("#CBD5E1"), 1.2))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(b_rect, 8, 8)

        painter.setPen(QColor("#64748B"))
        painter.setFont(fnt("Segoe UI", 9, bold=True))
        painter.drawText(QRectF(bx, box_y + 8, box_w, box_h * 0.25), Qt.AlignmentFlag.AlignCenter, lbl)

        painter.setPen(QColor("#1E3A5F"))
        painter.setFont(fnt("Segoe UI", 17, bold=True))
        painter.drawText(QRectF(bx, box_y + box_h * 0.28, box_w, box_h * 0.42), Qt.AlignmentFlag.AlignCenter, val)

        painter.setPen(QColor("#64748B"))
        painter.setFont(fnt("Segoe UI", 8))
        painter.drawText(QRectF(bx, box_y + box_h * 0.70, box_w, box_h * 0.25), Qt.AlignmentFlag.AlignCenter, sub)

    # Footer Seal & Signature
    painter.setPen(QColor("#475569"))
    painter.setFont(fnt("Segoe UI", 10))
    painter.drawText(
        QRectF(w * 0.12, h * 0.82, w * 0.30, h * 0.08),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        f"Issued: {date_label}\nOffline Verified • TypeMaster Pro",
    )

    # Gold Seal Circle
    seal_r = min(w, h) * 0.055
    seal_cx = w * 0.80
    seal_cy = h * 0.84
    painter.setPen(QPen(QColor("#C89B3C"), 2.5))
    painter.setBrush(QColor("#FEF3C7"))
    painter.drawEllipse(QRectF(seal_cx - seal_r, seal_cy - seal_r, seal_r * 2, seal_r * 2))
    painter.setPen(QColor("#92400E"))
    painter.setFont(fnt("Segoe UI", 8, bold=True))
    painter.drawText(
        QRectF(seal_cx - seal_r, seal_cy - seal_r, seal_r * 2, seal_r * 2),
        Qt.AlignmentFlag.AlignCenter,
        "VERIFIED\nOFFLINE",
    )


def export_certificate_pdf(
    output_path: Path | str,
    recipient_name: str,
    net_wpm: float,
    gross_wpm: float,
    accuracy: float,
    duration_label: str,
    date_label: str,
    test_type: str = "Typing Speed Test",
) -> Path:
    """Export a high-resolution landscape PDF certificate to output_path."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(out))
    layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.Letter),
        QPageLayout.Orientation.Landscape,
        QMarginsF(10, 10, 10, 10),
    )
    writer.setPageLayout(layout)
    writer.setResolution(150)

    painter = QPainter(writer)
    try:
        rect = QRectF(0, 0, writer.width(), writer.height())
        render_certificate(
            painter,
            rect,
            recipient_name=recipient_name,
            net_wpm=net_wpm,
            gross_wpm=gross_wpm,
            accuracy=accuracy,
            duration_label=duration_label,
            date_label=date_label,
            test_type=test_type,
        )
    finally:
        painter.end()

    return out
