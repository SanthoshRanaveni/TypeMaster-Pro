"""Reusable session result panel with stars, friendly feedback, and per-key heatmap."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.engine import TypingEngine
from app.core.metrics import MetricsSnapshot
from app.ui.styles import ThemePalette
from app.ui.widgets.virtual_keyboard import VirtualKeyboardWidget


class ResultPanel(QFrame):
    """Post-lesson / post-test summary card with heatmap and actions."""

    retry_clicked = Signal()
    next_clicked = Signal()

    def __init__(
        self,
        layout_id: str = "qwerty",
        palette: ThemePalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top = QHBoxLayout()
        self.status_badge = QLabel("PASSED")
        self.status_badge.setStyleSheet("font-size: 16px; font-weight: 800;")
        self.stars_label = QLabel("★ ★ ★")
        self.stars_label.setStyleSheet("font-size: 20px; color: #FBBF24; font-weight: 700;")
        self.pb_label = QLabel("")
        self.pb_label.setStyleSheet("font-size: 12px; font-weight: 700; color: #34D399;")
        top.addWidget(self.status_badge)
        top.addSpacing(12)
        top.addWidget(self.stars_label)
        top.addStretch(1)
        top.addWidget(self.pb_label)
        lay.addLayout(top)

        self.stats_label = QLabel("")
        self.stats_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        lay.addWidget(self.stats_label)

        self.feedback_label = QLabel("")
        self.feedback_label.setWordWrap(True)
        self.feedback_label.setObjectName("MutedLabel")
        lay.addWidget(self.feedback_label)

        self.heatmap_kb = VirtualKeyboardWidget(layout_id=layout_id, palette=palette)
        self.heatmap_kb.setMinimumHeight(210)
        self.heatmap_kb.setMaximumHeight(230)
        lay.addWidget(self.heatmap_kb)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.retry_btn = QPushButton("Retry")
        self.retry_btn.clicked.connect(self.retry_clicked.emit)
        self.next_btn = QPushButton("Next Step →")
        self.next_btn.setObjectName("PrimaryButton")
        self.next_btn.clicked.connect(self.next_clicked.emit)
        actions.addWidget(self.retry_btn)
        actions.addWidget(self.next_btn)
        lay.addLayout(actions)

    def set_palette(self, palette: ThemePalette) -> None:
        self.heatmap_kb.set_palette(palette)

    def set_layout_id(self, layout_id: str) -> None:
        self.heatmap_kb.set_layout(layout_id)

    def show_result(
        self,
        snapshot: MetricsSnapshot,
        engine: TypingEngine,
        passed: bool,
        stars: int,
        feedback: str,
        personal_best_text: str = "",
        show_next: bool = True,
        next_label: str = "Next Step →",
        show_numpad: bool = False,
    ) -> None:
        """Populate metrics, stars, feedback, and per-key accuracy heatmap."""
        if passed:
            self.status_badge.setText("PASSED")
            self.status_badge.setStyleSheet("font-size: 16px; font-weight: 800; color: #34D399;")
        else:
            self.status_badge.setText("KEEP PRACTICING")
            self.status_badge.setStyleSheet("font-size: 16px; font-weight: 800; color: #FB7185;")

        star_str = " ".join("★" if i < stars else "☆" for i in range(3))
        self.stars_label.setText(star_str)
        self.pb_label.setText(personal_best_text)
        self.stats_label.setText(
            f"Net WPM: {snapshot.net_wpm:.1f}   |   Gross WPM: {snapshot.gross_wpm:.1f}   |   "
            f"Accuracy: {snapshot.accuracy:.1f}%   |   Errors: {snapshot.error_count}   |   "
            f"Consistency: {snapshot.consistency:.0f}%"
        )
        self.feedback_label.setText(feedback)

        acc_map: dict[str, float] = {}
        for ch, stat in engine.key_stats.items():
            if stat.attempts > 0:
                acc_map[ch] = ((stat.attempts - stat.errors) / stat.attempts) * 100.0
        self.heatmap_kb.set_numpad_visible(show_numpad)
        self.heatmap_kb.set_heatmap_data(acc_map, enabled=True)

        self.next_btn.setVisible(show_next)
        self.next_btn.setEnabled(passed)
        self.next_btn.setText(next_label)
