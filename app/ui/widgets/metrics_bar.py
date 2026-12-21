"""Reusable live metrics bar with color-coded accent tiles."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.core.metrics import MetricsSnapshot, format_duration


class _MetricTile(QFrame):
    """Compact metric card with a colored top accent bar."""

    def __init__(
        self, title: str, initial: str = "0", accent_hex: str = "#6366F1", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        stripe = QFrame()
        stripe.setFixedHeight(3)
        stripe.setStyleSheet(
            f"background-color: {accent_hex}; border-top-left-radius: 14px; border-top-right-radius: 14px;"
        )
        outer.addWidget(stripe)

        inner = QVBoxLayout()
        inner.setContentsMargins(12, 9, 12, 10)
        inner.setSpacing(2)

        self.label = QLabel(title)
        self.label.setObjectName("MetricLabel")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.value = QLabel(initial)
        self.value.setObjectName("MetricValue")
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        inner.addWidget(self.label)
        inner.addWidget(self.value)
        outer.addLayout(inner)

    def set_value(self, text: str) -> None:
        self.value.setText(text)


class MetricsBarWidget(QWidget):
    """Horizontal bar of real-time typing metrics."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.net_wpm = _MetricTile("Net WPM", "0", "#6366F1")
        self.gross_wpm = _MetricTile("Gross WPM", "0", "#38BDF8")
        self.cpm = _MetricTile("CPM", "0", "#818CF8")
        self.accuracy = _MetricTile("Accuracy", "100%", "#34D399")
        self.errors = _MetricTile("Errors", "0", "#FB7185")
        self.elapsed = _MetricTile("Time", "00:00", "#94A3B8")
        self.consistency = _MetricTile("Consistency", "100%", "#FBBF24")

        for tile in (
            self.net_wpm,
            self.gross_wpm,
            self.cpm,
            self.accuracy,
            self.errors,
            self.elapsed,
            self.consistency,
        ):
            layout.addWidget(tile, 1)

    def update_metrics(self, snapshot: MetricsSnapshot, time_override: float | None = None) -> None:
        """Update all metric tiles from a MetricsSnapshot."""
        self.net_wpm.set_value(f"{snapshot.net_wpm:.0f}")
        self.gross_wpm.set_value(f"{snapshot.gross_wpm:.0f}")
        self.cpm.set_value(f"{snapshot.cpm:.0f}")
        self.accuracy.set_value(f"{snapshot.accuracy:.1f}%")
        self.errors.set_value(str(snapshot.error_count))
        secs = snapshot.elapsed_seconds if time_override is None else time_override
        self.elapsed.set_value(format_duration(secs))
        self.consistency.set_value(f"{snapshot.consistency:.0f}%")

    def reset(self, initial_time: float = 0.0) -> None:
        """Reset all displayed metrics to zero/defaults."""
        self.net_wpm.set_value("0")
        self.gross_wpm.set_value("0")
        self.cpm.set_value("0")
        self.accuracy.set_value("100%")
        self.errors.set_value("0")
        self.elapsed.set_value(format_duration(initial_time))
        self.consistency.set_value("100%")
