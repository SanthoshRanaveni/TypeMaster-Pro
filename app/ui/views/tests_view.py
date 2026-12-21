"""Timed Typing Speed Test View: 1/3/5/10 min durations, 5 text corpora, gross vs net WPM."""

from __future__ import annotations

import random

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.curriculum import generate_feedback_message
from app.core.engine import TypingEngine
from app.core.metrics import calculate_stars
from app.data.word_lists import (
    CODE_SNIPPETS_CORPUS,
    NUMBERS_CORPUS,
    QUOTES_CORPUS,
    STORIES_CORPUS,
    load_common_words,
)
from app.ui.styles import ThemePalette
from app.ui.widgets.metrics_bar import MetricsBarWidget
from app.ui.widgets.result_panel import ResultPanel
from app.ui.widgets.typing_widget import TypingCanvasWidget


class TestsView(QWidget):
    """Timed speed test mode with Gross vs Net WPM and certificate trigger."""

    session_recorded = Signal(dict)
    certificate_requested = Signal(dict)

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.layout_id = "qwerty"
        self.allow_backspace = True
        self.stop_on_error = False
        self._last_result_payload: dict | None = None
        self._build_ui()
        self.reset_test()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(2)
        title = QLabel("Typing Speed Tests")
        title.setObjectName("PageTitle")
        sub = QLabel("Standard timed assessments comparing Gross WPM vs Net WPM across multiple text genres.")
        sub.setObjectName("MutedLabel")
        t_box.addWidget(title)
        t_box.addWidget(sub)
        hdr.addLayout(t_box)
        hdr.addStretch(1)

        hdr.addWidget(QLabel("Duration:"))
        self.dur_combo = QComboBox()
        self.dur_combo.addItem("1 minute", 60)
        self.dur_combo.addItem("3 minutes", 180)
        self.dur_combo.addItem("5 minutes", 300)
        self.dur_combo.addItem("10 minutes", 600)
        self.dur_combo.currentIndexChanged.connect(lambda _i: self.reset_test())
        hdr.addWidget(self.dur_combo)

        hdr.addWidget(QLabel("Text Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItem("Common Words", "words")
        self.type_combo.addItem("Quotes", "quotes")
        self.type_combo.addItem("Stories", "stories")
        self.type_combo.addItem("Numbers", "numbers")
        self.type_combo.addItem("Code Snippets", "code")
        self.type_combo.currentIndexChanged.connect(lambda _i: self.reset_test())
        hdr.addWidget(self.type_combo)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.restart_btn = QPushButton("New Test")
        self.restart_btn.setObjectName("PrimaryButton")
        self.restart_btn.clicked.connect(self.reset_test)
        hdr.addWidget(self.pause_btn)
        hdr.addWidget(self.restart_btn)
        root.addLayout(hdr)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # Page 0: Active test
        run_page = QWidget()
        r_lay = QVBoxLayout(run_page)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(12)

        self.metrics_bar = MetricsBarWidget()
        r_lay.addWidget(self.metrics_bar)

        self.engine = TypingEngine()
        self.canvas = TypingCanvasWidget(self.engine, self.palette)
        self.canvas.keystroke_processed.connect(lambda _r: self._refresh())
        self.canvas.backspace_pressed.connect(self._refresh)
        self.canvas.session_completed.connect(self._finish_test)
        r_lay.addWidget(self.canvas, 1)

        self.status_label = QLabel("Timer begins on your first keystroke.")
        self.status_label.setObjectName("MutedLabel")
        r_lay.addWidget(self.status_label)
        self.stack.addWidget(run_page)

        # Page 1: Results
        res_page = QWidget()
        res_lay = QVBoxLayout(res_page)
        res_lay.setContentsMargins(0, 0, 0, 0)
        res_lay.setSpacing(10)
        self.result_panel = ResultPanel(self.layout_id, self.palette)
        self.result_panel.retry_clicked.connect(self.reset_test)
        self.result_panel.next_clicked.connect(self._emit_certificate_request)
        res_lay.addWidget(self.result_panel, 1)
        self.stack.addWidget(res_page)

        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    def apply_settings(
        self,
        palette: ThemePalette,
        layout_id: str,
        allow_backspace: bool,
        stop_on_error: bool,
        font_size: int,
        dyslexia_font: bool,
    ) -> None:
        self.palette = palette
        self.layout_id = layout_id
        self.allow_backspace = allow_backspace
        self.stop_on_error = stop_on_error
        self.canvas.set_palette(palette)
        self.canvas.set_typing_font(font_size, dyslexia_font)
        self.engine.set_mode(allow_backspace, stop_on_error)
        self.result_panel.set_palette(palette)
        self.result_panel.set_layout_id(layout_id)

    def _generate_passage(self, duration_sec: int, text_type: str) -> str:
        # Ensure enough words for up to ~150 WPM over the selected duration
        needed_words = max(120, int((duration_sec / 60.0) * 165))
        if text_type == "words":
            words = load_common_words()
            pool = [w for w in words if 2 <= len(w) <= 8] or list(words)
            return " ".join(random.choice(pool) for _ in range(needed_words))
        if text_type == "quotes":
            chunks: list[str] = []
            while len(" ".join(chunks).split()) < needed_words:
                chunks.append(random.choice(QUOTES_CORPUS))
            return " ".join(chunks)
        if text_type == "stories":
            chunks = []
            while len(" ".join(chunks).split()) < needed_words:
                chunks.append(random.choice(STORIES_CORPUS))
            return " ".join(chunks)
        if text_type == "numbers":
            chunks = []
            while len(" ".join(chunks).split()) < needed_words:
                chunks.append(random.choice(NUMBERS_CORPUS))
            return " ".join(chunks)
        # code snippets
        chunks = []
        while len(" ".join(chunks).split()) < needed_words:
            chunks.append(random.choice(CODE_SNIPPETS_CORPUS))
        return "\n\n".join(chunks)

    def reset_test(self) -> None:
        dur = int(self.dur_combo.currentData() or 60)
        ttype = str(self.type_combo.currentData() or "words")
        text = self._generate_passage(dur, ttype)
        self.engine.reset(text)
        self.engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.canvas.refresh_text()
        self.metrics_bar.reset(dur)
        self.pause_btn.setText("Pause")
        self.status_label.setText(
            f"Ready: {self.dur_combo.currentText()} ({self.type_combo.currentText()}). Start typing!"
        )
        self.stack.setCurrentIndex(0)

    def _toggle_pause(self) -> None:
        if not self.engine.started or self.engine.finished:
            return
        if self.engine.paused:
            self.engine.resume()
            self.pause_btn.setText("Pause")
            self.canvas.setFocus()
        else:
            self.engine.pause()
            self.pause_btn.setText("Resume")
        self.canvas.update()

    def _on_tick(self) -> None:
        if self.engine.started and not self.engine.finished and not self.engine.paused:
            dur = int(self.dur_combo.currentData() or 60)
            rem = max(0.0, dur - self.engine.elapsed_seconds())
            self.metrics_bar.update_metrics(self.engine.get_metrics(), time_override=rem)
            if rem <= 0.0:
                self._finish_test()

    def _refresh(self) -> None:
        dur = int(self.dur_combo.currentData() or 60)
        rem = max(0.0, dur - self.engine.elapsed_seconds())
        snap = self.engine.get_metrics()
        self.metrics_bar.update_metrics(snap, time_override=rem)
        self.status_label.setText(
            f"Gross {snap.gross_wpm:.0f} WPM vs Net {snap.net_wpm:.0f} WPM  |  Accuracy {snap.accuracy:.1f}%"
        )

    def _finish_test(self) -> None:
        if self.stack.currentIndex() == 1:
            return
        self.engine.force_finish()
        dur = int(self.dur_combo.currentData() or 60)
        snap = self.engine.get_metrics(live_smoothing=False)
        passed = snap.accuracy >= 85.0 and snap.net_wpm >= 10.0
        stars = calculate_stars(snap.net_wpm, snap.accuracy, 25.0, 90.0)
        feedback = generate_feedback_message(snap, self.engine, passed, 25.0, 90.0)
        diff = snap.gross_wpm - snap.net_wpm
        pb_text = f"Gross vs Net Penalty: -{diff:.1f} WPM"

        self.result_panel.show_result(
            snap,
            self.engine,
            passed=True,
            stars=max(1, stars),
            feedback=feedback,
            personal_best_text=pb_text,
            show_next=True,
            next_label="Export PDF Certificate →",
        )
        self.result_panel.next_btn.setEnabled(True)
        self.stack.setCurrentIndex(1)

        self._last_result_payload = {
            "net_wpm": snap.net_wpm,
            "gross_wpm": snap.gross_wpm,
            "accuracy": snap.accuracy,
            "duration_label": self.dur_combo.currentText(),
            "test_type": f"{self.type_combo.currentText()} Speed Test",
        }
        self.session_recorded.emit({
            "kind": "speed_test",
            "stage_id": 0,
            "duration_seconds": float(dur),
            "passed": True,
            "stars": stars,
            "notes": self.type_combo.currentText(),
            "snapshot": snap,
            "engine": self.engine,
        })

    def _emit_certificate_request(self) -> None:
        if self._last_result_payload:
            self.certificate_requested.emit(self._last_result_payload)
