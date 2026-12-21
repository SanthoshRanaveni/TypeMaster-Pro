"""On-screen virtual keyboard with finger zones, next-key highlights, and accuracy heatmap."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.core.layouts import (
    FINGER_COLORS_DARK,
    FINGER_COLORS_LIGHT,
    FINGER_LABELS,
    Finger,
    KeyboardLayout,
    KeySpec,
    find_key_for_char,
    get_layout,
)
from app.ui.styles import ThemePalette, get_palette


class VirtualKeyboardWidget(QWidget):
    """Responsive custom-painted keyboard with finger color-coding and heatmap mode."""

    def __init__(
        self,
        layout_id: str = "qwerty",
        palette: ThemePalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.layout_spec: KeyboardLayout = get_layout(layout_id)
        self.palette: ThemePalette = palette or get_palette("dark")
        self.target_char: str = ""
        self.prefer_numpad: bool = False
        self.show_numpad: bool = False
        self.show_finger_colors: bool = True
        self.heatmap_mode: bool = False
        self.heatmap_accuracy: dict[str, float] = {}

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(235)
        self.setMaximumHeight(285)

    def set_layout(self, layout_id: str) -> None:
        self.layout_spec = get_layout(layout_id)
        self.update()

    def set_palette(self, palette: ThemePalette) -> None:
        self.palette = palette
        self.update()

    def set_target_char(self, ch: str, prefer_numpad: bool = False) -> None:
        self.target_char = ch
        self.prefer_numpad = prefer_numpad
        self.update()

    def set_numpad_visible(self, visible: bool) -> None:
        self.show_numpad = visible
        self.update()

    def set_heatmap_data(self, accuracy_by_key: dict[str, float], enabled: bool = True) -> None:
        """Enable or update per-key accuracy heatmap (0..100)."""
        self.heatmap_accuracy = {k.lower(): v for k, v in accuracy_by_key.items()}
        self.heatmap_mode = enabled
        self.update()

    def _finger_color(self, finger: Finger) -> QColor:
        mapping = FINGER_COLORS_DARK if self.palette.is_dark else FINGER_COLORS_LIGHT
        return QColor(mapping[finger])

    def _heatmap_color(self, key: KeySpec) -> QColor | None:
        if key.is_modifier or not key.base:
            return None
        acc = self.heatmap_accuracy.get(key.base.lower())
        if acc is None:
            return None
        if acc >= 95.0:
            return QColor("#10B981" if self.palette.is_dark else "#6EE7B7")
        if acc >= 85.0:
            return QColor("#F59E0B" if self.palette.is_dark else "#FDE68A")
        return QColor("#EF4444" if self.palette.is_dark else "#FCA5A5")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        p = self.palette
        w = float(self.width())
        h = float(self.height())

        # Outer panel
        painter.setPen(QPen(QColor(p.border), 1.0))
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)

        # Top hint banner pill
        banner_h = 30.0
        primary_key, shift_key = (
            find_key_for_char(self.layout_spec, self.target_char, self.prefer_numpad)
            if not self.heatmap_mode
            else (None, None)
        )
        hint_text = self._build_hint_text(primary_key, shift_key)
        hint_pill = QRectF(14, 7, w - 28, banner_h - 4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(p.bg_surface))
        painter.drawRoundedRect(hint_pill, 8, 8)
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        painter.setPen(QColor(p.accent_hover if (primary_key and p.is_dark) else (p.accent if primary_key else p.text_secondary)))
        painter.drawText(
            QRectF(24, 7, w - 48, banner_h - 4),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            hint_text,
        )

        # Calculate geometry for main 15u keyboard + optional 4u numpad
        legend_h = 26.0
        kb_top = banner_h + 6.0
        kb_height = h - kb_top - legend_h - 10.0
        total_units = 19.6 if self.show_numpad else 15.0
        avail_w = w - 28.0
        gap = 5.0
        unit_w = min(56.0, (avail_w - gap * (total_units - 1)) / total_units)
        row_h = min(40.0, (kb_height - gap * 4) / 5.0)
        main_kb_w = unit_w * 15.0 + gap * 14.0
        total_kb_w = main_kb_w + (unit_w * 4.0 + gap * 4.0 + 16.0 if self.show_numpad else 0.0)
        start_x = max(14.0, (w - total_kb_w) / 2.0)

        self._draw_key_grid(
            painter,
            self.layout_spec.rows,
            start_x,
            kb_top,
            unit_w,
            row_h,
            gap,
            primary_key,
            shift_key,
        )

        if self.show_numpad:
            np_x = start_x + main_kb_w + 18.0
            self._draw_key_grid(
                painter,
                self.layout_spec.numpad_rows,
                np_x,
                kb_top,
                unit_w,
                row_h,
                gap,
                primary_key,
                shift_key,
            )

        # Bottom finger color legend
        self._draw_finger_legend(painter, QRectF(14, h - legend_h - 4, w - 28, legend_h))

    def _build_hint_text(self, primary: KeySpec | None, shift: KeySpec | None) -> str:
        if self.heatmap_mode:
            return "Per-Key Accuracy Heatmap  |  Green: ≥95%   Amber: 85-94%   Red: <85%"
        if primary is None:
            return f"Layout: {self.layout_spec.name}  |  Keep fingers resting on the home row"
        finger_name = FINGER_LABELS[primary.finger]
        shown = "Space" if self.target_char == " " else ("Enter" if self.target_char == "\n" else self.target_char)
        if shift is not None:
            shift_finger = FINGER_LABELS[shift.finger]
            return f"Next: '{shown}'  —  Hold {shift.label} ({shift_finger}) + press with {finger_name}"
        return f"Next: '{shown}'  —  Use {finger_name}"

    def _draw_key_grid(
        self,
        painter: QPainter,
        rows: tuple[tuple[KeySpec, ...], ...],
        start_x: float,
        start_y: float,
        unit_w: float,
        row_h: float,
        gap: float,
        primary: KeySpec | None,
        shift: KeySpec | None,
    ) -> None:
        p = self.palette
        key_font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        small_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)

        y = start_y
        for row in rows:
            x = start_x
            for key in row:
                kw = key.width * unit_w + (key.width - 1.0) * gap
                rect = QRectF(x, y, kw, row_h)

                is_target = primary is not None and key.key_id == primary.key_id
                is_shift_target = shift is not None and key.key_id == shift.key_id

                fill = QColor(p.bg_surface)
                border_col = QColor(p.border)
                text_col = QColor(p.text_primary)
                border_w = 1.0

                if self.heatmap_mode:
                    hm = self._heatmap_color(key)
                    if hm is not None:
                        fill = hm
                        text_col = QColor("#0F172A" if not p.is_dark or hm.lightness() > 140 else "#FFFFFF")
                elif is_target or is_shift_target:
                    fill = QColor(p.accent)
                    border_col = QColor(p.caret)
                    border_w = 2.0
                    text_col = QColor("#FFFFFF")
                elif self.show_finger_colors and not key.is_modifier:
                    fc = self._finger_color(key.finger)
                    fc.setAlpha(62 if p.is_dark else 165)
                    fill = fc

                # Tactile 3D keycap base shadow
                shadow_col = QColor("#05080E" if p.is_dark else "#CBD5E1")
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(shadow_col)
                painter.drawRoundedRect(QRectF(x, y + 3.0, kw, row_h), 7, 7)

                # Glowing halo for active key
                if (is_target or is_shift_target) and not self.heatmap_mode:
                    halo = QColor(p.accent)
                    halo.setAlpha(85)
                    painter.setPen(QPen(halo, 4.0))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(QRectF(x - 1, y - 1, kw + 2, row_h), 8, 8)

                cap_rect = QRectF(x, y, kw, row_h - 2.0)
                if (is_target or is_shift_target) and not self.heatmap_mode:
                    grad = QLinearGradient(cap_rect.topLeft(), cap_rect.bottomRight())
                    grad.setColorAt(0.0, QColor(p.accent))
                    grad.setColorAt(1.0, QColor(p.accent_secondary))
                    painter.setBrush(grad)
                else:
                    painter.setBrush(fill)
                painter.setPen(QPen(border_col, border_w))
                painter.drawRoundedRect(cap_rect, 7, 7)

                # Tactile home-row bump indicator on F and J (index home keys)
                if key.key_id in ("r2_3", "r2_6"):
                    bump_w = 10.0
                    painter.setPen(QPen(QColor("#FFFFFF" if is_target else p.text_muted), 2.0))
                    painter.drawLine(
                        int(cap_rect.center().x() - bump_w / 2),
                        int(cap_rect.bottom() - 5),
                        int(cap_rect.center().x() + bump_w / 2),
                        int(cap_rect.bottom() - 5),
                    )

                painter.setPen(text_col)
                painter.setFont(small_font if ("\n" in key.label or len(key.label) > 2) else key_font)
                painter.drawText(cap_rect, Qt.AlignmentFlag.AlignCenter, key.label)

                x += kw + gap
            y += row_h + gap

    def _draw_finger_legend(self, painter: QPainter, rect: QRectF) -> None:
        p = self.palette
        items = [
            (Finger.L_PINKY, "L Pinky"),
            (Finger.L_RING, "L Ring"),
            (Finger.L_MIDDLE, "L Mid"),
            (Finger.L_INDEX, "L Index"),
            (Finger.THUMB, "Thumbs"),
            (Finger.R_INDEX, "R Index"),
            (Finger.R_MIDDLE, "R Mid"),
            (Finger.R_RING, "R Ring"),
            (Finger.R_PINKY, "R Pinky"),
        ]
        painter.setFont(QFont("Segoe UI", 8))
        slot_w = rect.width() / len(items)
        for idx, (finger, label) in enumerate(items):
            sx = rect.left() + idx * slot_w
            dot_rect = QRectF(sx + 4, rect.center().y() - 5, 10, 10)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._finger_color(finger))
            painter.drawRoundedRect(dot_rect, 3, 3)
            painter.setPen(QColor(p.text_muted))
            painter.drawText(
                QRectF(sx + 18, rect.top(), slot_w - 20, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
