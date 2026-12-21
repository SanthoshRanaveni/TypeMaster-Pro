"""High-performance custom QPainter typing canvas widget."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QKeyEvent,
    QLinearGradient,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.core.engine import CharState, KeystrokeResult, TypingEngine
from app.ui.styles import ThemePalette, get_palette


_IGNORED_KEYS = {
    Qt.Key.Key_Shift,
    Qt.Key.Key_Control,
    Qt.Key.Key_Alt,
    Qt.Key.Key_AltGr,
    Qt.Key.Key_Meta,
    Qt.Key.Key_CapsLock,
    Qt.Key.Key_NumLock,
    Qt.Key.Key_ScrollLock,
    Qt.Key.Key_Escape,
    Qt.Key.Key_Left,
    Qt.Key.Key_Right,
    Qt.Key.Key_Up,
    Qt.Key.Key_Down,
    Qt.Key.Key_Home,
    Qt.Key.Key_End,
    Qt.Key.Key_PageUp,
    Qt.Key.Key_PageDown,
    Qt.Key.Key_Insert,
    Qt.Key.Key_Delete,
    Qt.Key.Key_F1,
    Qt.Key.Key_F2,
    Qt.Key.Key_F3,
    Qt.Key.Key_F4,
    Qt.Key.Key_F5,
    Qt.Key.Key_F6,
    Qt.Key.Key_F7,
    Qt.Key.Key_F8,
    Qt.Key.Key_F9,
    Qt.Key.Key_F10,
    Qt.Key.Key_F11,
    Qt.Key.Key_F12,
    Qt.Key.Key_Print,
    Qt.Key.Key_Pause,
    Qt.Key.Key_Menu,
}


@dataclass
class _GlyphPos:
    """Cached layout coordinates for a single character index."""

    index: int
    char: str
    line_idx: int
    x: float
    y: float
    width: float
    height: float


def choose_typing_font(size_pt: int = 22, dyslexia_friendly: bool = False) -> QFont:
    """Select a crisp monospace (or dyslexia-friendly) font installed on Windows."""
    if dyslexia_friendly:
        preferred = ["OpenDyslexicMono", "OpenDyslexic", "Lexend", "Comic Sans MS", "Consolas"]
    else:
        preferred = ["JetBrains Mono", "Cascadia Mono", "Consolas", "Courier New"]

    available = set(QFontDatabase.families())
    chosen = "Consolas"
    for family in preferred:
        if family in available:
            chosen = family
            break
    font = QFont(chosen, size_pt)
    font.setStyleHint(QFont.StyleHint.Monospace)
    return font


class TypingCanvasWidget(QWidget):
    """Lag-free QPainter typing display with live caret, wrapping, and key capture."""

    keystroke_processed = Signal(object)  # emits KeystrokeResult
    session_completed = Signal()
    backspace_pressed = Signal()

    def __init__(
        self,
        engine: TypingEngine | None = None,
        palette: ThemePalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine or TypingEngine()
        self.palette = palette or get_palette("dark")
        self.font_size_pt = 22
        self.dyslexia_friendly = False
        self._font = choose_typing_font(self.font_size_pt, self.dyslexia_friendly)

        self._glyphs: list[_GlyphPos] = []
        self._line_count = 1
        self._line_height = 40.0
        self._padding_x = 24.0
        self._padding_y = 20.0
        self._scroll_y = 0.0
        self._caret_visible = True
        self._layout_dirty = True

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(180)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setCursor(Qt.CursorShape.IBeamCursor)

        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(530)
        self._blink_timer.timeout.connect(self._toggle_caret)
        self._blink_timer.start()

    def set_engine(self, engine: TypingEngine) -> None:
        """Attach a TypingEngine instance and rebuild layout."""
        self.engine = engine
        self._scroll_y = 0.0
        self._layout_dirty = True
        self.update()

    def set_palette(self, palette: ThemePalette) -> None:
        """Apply updated color palette."""
        self.palette = palette
        self.update()

    def set_typing_font(self, size_pt: int, dyslexia_friendly: bool) -> None:
        """Update font size or dyslexia-friendly typeface."""
        self.font_size_pt = max(14, min(36, size_pt))
        self.dyslexia_friendly = dyslexia_friendly
        self._font = choose_typing_font(self.font_size_pt, self.dyslexia_friendly)
        self._layout_dirty = True
        self.update()

    def refresh_text(self) -> None:
        """Force layout recalculation after engine text changes."""
        self._scroll_y = 0.0
        self._layout_dirty = True
        self._caret_visible = True
        self.update()

    def _toggle_caret(self) -> None:
        if self.hasFocus() and not self.engine.paused:
            self._caret_visible = not self._caret_visible
            self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._layout_dirty = True
        super().resizeEvent(event)

    def focusInEvent(self, event) -> None:  # noqa: N802
        self._caret_visible = True
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802
        self.update()
        super().focusOutEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        super().mousePressEvent(event)

    def _rebuild_layout(self) -> None:
        self._glyphs.clear()
        text = self.engine.target_text
        fm = QFontMetricsF(self._font)
        self._line_height = fm.height() * 1.55
        max_width = max(200.0, self.width() - 2 * self._padding_x)

        x = self._padding_x
        y = self._padding_y
        line_idx = 0
        space_w = fm.horizontalAdvance(" ")

        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\n":
                self._glyphs.append(
                    _GlyphPos(i, ch, line_idx, x, y, max(space_w, 12.0), fm.height())
                )
                line_idx += 1
                x = self._padding_x
                y += self._line_height
                i += 1
                continue

            # Word-wrap at whitespace boundaries so words stay intact when possible.
            if not ch.isspace() and (i == 0 or text[i - 1].isspace()):
                word_end = i
                word_w = 0.0
                while word_end < n and not text[word_end].isspace():
                    word_w += fm.horizontalAdvance(text[word_end])
                    word_end += 1
                if x > self._padding_x and (x - self._padding_x + word_w) > max_width:
                    line_idx += 1
                    x = self._padding_x
                    y += self._line_height

            w = fm.horizontalAdvance(ch)
            if w <= 0:
                w = space_w
            if x > self._padding_x and (x - self._padding_x + w) > max_width:
                line_idx += 1
                x = self._padding_x
                y += self._line_height

            self._glyphs.append(_GlyphPos(i, ch, line_idx, x, y, w, fm.height()))
            x += w
            i += 1

        self._line_count = line_idx + 1
        self._layout_dirty = False
        self._ensure_caret_visible()

    def _ensure_caret_visible(self) -> None:
        if not self._glyphs:
            self._scroll_y = 0.0
            return
        idx = min(self.engine.cursor, len(self._glyphs) - 1)
        caret_y = self._glyphs[idx].y
        view_h = max(100.0, float(self.height()))
        # Keep active line comfortably in the upper-middle band.
        target_top = caret_y - self._line_height * 1.2
        max_scroll = max(
            0.0,
            (self._padding_y * 2 + self._line_count * self._line_height) - view_h,
        )
        if caret_y - self._scroll_y > view_h - self._line_height * 1.6:
            self._scroll_y = min(max_scroll, max(0.0, target_top))
        elif caret_y - self._scroll_y < self._padding_y:
            self._scroll_y = max(0.0, target_top)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key in _IGNORED_KEYS:
            event.ignore()
            return

        # Allow global Ctrl shortcuts (except backspace/typing) to propagate cleanly.
        mods = event.modifiers()
        if mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            if key != Qt.Key.Key_Backspace:
                event.ignore()
                return

        if key == Qt.Key.Key_Backspace:
            if self.engine.process_backspace():
                self._caret_visible = True
                self._ensure_caret_visible()
                self.backspace_pressed.emit()
                self.update()
            event.accept()
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            typed_char = "\n"
        elif key == Qt.Key.Key_Tab:
            typed_char = "\t"
        else:
            typed_char = event.text()

        # Ignore empty or control-character strings (ASCII < 32 other than \n / \t).
        if not typed_char:
            event.ignore()
            return
        if len(typed_char) == 1 and ord(typed_char) < 32 and typed_char not in ("\n", "\t"):
            event.ignore()
            return

        last_result: KeystrokeResult | None = None
        for ch in typed_char:
            last_result = self.engine.process_char(ch)
            if last_result.accepted:
                self.keystroke_processed.emit(last_result)
            if last_result.finished:
                self.session_completed.emit()
                break

        self._caret_visible = True
        self._ensure_caret_visible()
        self.update()
        event.accept()

    def paintEvent(self, event) -> None:  # noqa: N802
        if self._layout_dirty:
            self._rebuild_layout()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        p = self.palette
        rect = self.rect()

        # Card surface background with focus glow ring
        if self.hasFocus() and not self.engine.paused:
            glow = QColor(p.accent)
            glow.setAlpha(42)
            painter.setPen(QPen(glow, 5.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(2.5, 2.5, rect.width() - 5, rect.height() - 5), 14, 14)

        painter.setPen(
            QPen(QColor(p.accent if self.hasFocus() else p.border), 1.6 if self.hasFocus() else 1.0)
        )
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(2, 2, rect.width() - 4, rect.height() - 4), 14, 14)

        # Integrated sleek top progress stripe
        total_chars = max(1, len(self.engine.target_text))
        progress = max(0.0, min(1.0, self.engine.cursor / total_chars))
        if progress > 0.0:
            bar_w = (rect.width() - 28.0) * progress
            grad = QLinearGradient(14, 0, rect.width() - 14, 0)
            grad.setColorAt(0.0, QColor(p.accent))
            grad.setColorAt(1.0, QColor(p.accent_secondary))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawRoundedRect(QRectF(14, 4, max(6.0, bar_w), 3.5), 2, 2)

        painter.setFont(self._font)
        fm = QFontMetricsF(self._font)
        ascent = fm.ascent()

        painter.save()
        painter.setClipRect(QRectF(8, 10, rect.width() - 16, rect.height() - 18))

        states = self.engine.states
        cursor = self.engine.cursor
        n = len(self._glyphs)

        for glyph in self._glyphs:
            draw_y = glyph.y - self._scroll_y
            if draw_y + self._line_height < 0 or draw_y > rect.height():
                continue

            state = states[glyph.index] if glyph.index < len(states) else CharState.PENDING
            char_rect = QRectF(glyph.x - 1, draw_y + 1, glyph.width + 2, glyph.height - 2)

            if glyph.index == cursor and not self.engine.finished:
                active_bg = QColor(p.accent)
                active_bg.setAlpha(36 if p.is_dark else 26)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(active_bg)
                painter.drawRoundedRect(char_rect, 5, 5)

            if state == CharState.INCORRECT:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(p.error_bg))
                painter.drawRoundedRect(char_rect, 5, 5)
                painter.setPen(QColor(p.error_fg))
            elif state == CharState.CORRECT:
                painter.setPen(QColor(p.correct_fg))
            else:
                painter.setPen(QColor(p.text_muted if glyph.index > cursor else p.text_primary))

            display_char = glyph.char
            if glyph.char == "\n":
                display_char = "↵"
            elif glyph.char == " " and state == CharState.INCORRECT:
                display_char = "·"

            painter.drawText(
                QRectF(glyph.x, draw_y, glyph.width + 2, glyph.height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                display_char,
            )

            # Underline the active expected character + draw animated vertical caret
            if glyph.index == cursor and not self.engine.finished:
                underline_y = draw_y + ascent + 5
                painter.setPen(QPen(QColor(p.caret), 2.5))
                painter.drawLine(
                    int(glyph.x), int(underline_y), int(glyph.x + glyph.width), int(underline_y)
                )
                if self._caret_visible and self.hasFocus() and not self.engine.paused:
                    painter.setPen(QPen(QColor(p.caret), 2.5))
                    painter.drawLine(
                        int(glyph.x),
                        int(draw_y + 2),
                        int(glyph.x),
                        int(draw_y + glyph.height - 2),
                    )

        # Draw caret at end if finished
        if n > 0 and cursor >= n and self._caret_visible and self.hasFocus():
            last = self._glyphs[-1]
            cx = last.x + last.width
            cy = last.y - self._scroll_y
            painter.setPen(QPen(QColor(p.correct_fg), 2.5))
            painter.drawLine(int(cx), int(cy + 2), int(cx), int(cy + last.height - 2))

        painter.restore()

        # Subtle click-to-focus pill when unfocused and not finished
        if not self.hasFocus() and not self.engine.finished:
            pill_rect = QRectF(rect.width() - 210, rect.height() - 34, 194, 24)
            painter.setPen(QPen(QColor(p.border), 1.0))
            painter.setBrush(QColor(p.accent_soft))
            painter.drawRoundedRect(pill_rect, 12, 12)
            hint_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
            painter.setFont(hint_font)
            painter.setPen(QColor(p.accent_hover if p.is_dark else p.accent))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, "Click here to focus & type")

        # Paused overlay
        if self.engine.paused:
            overlay = QColor(p.bg_app)
            overlay.setAlpha(210)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(overlay)
            painter.drawRoundedRect(QRectF(2, 2, rect.width() - 4, rect.height() - 4), 14, 14)
            painter.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
            painter.setPen(QColor(p.text_primary))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Session Paused — Click Resume")
