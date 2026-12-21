"""Standalone Practice View supporting row words, adaptive drills, custom text, and special tracks."""

from __future__ import annotations

from pathlib import Path
import random

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.curriculum import generate_feedback_message, get_stages
from app.core.engine import TypingEngine
from app.core.word_filter import generate_practice_text
from app.data.word_lists import CODE_SNIPPETS_CORPUS, NUMBERS_CORPUS, PUNCTUATION_CORPUS
from app.ui.styles import ThemePalette
from app.ui.widgets.metrics_bar import MetricsBarWidget
from app.ui.widgets.typing_widget import TypingCanvasWidget
from app.ui.widgets.virtual_keyboard import VirtualKeyboardWidget


class PracticeView(QWidget):
    """Flexible practice studio: row words, special tracks, adaptive drills, and custom text."""

    session_recorded = Signal(dict)
    custom_text_saved = Signal(str, str)  # (title, content)
    adaptive_requested = Signal()

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.layout_id = "qwerty"
        self.allow_backspace = True
        self.stop_on_error = False
        self.hide_virtual_keyboard = False

        self._saved_custom_texts: dict[str, str] = {}
        self._build_ui()
        self.generate_new()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(2)
        title = QLabel("Practice Studio")
        title.setObjectName("PageTitle")
        sub = QLabel("Row-filtered word drills, special tracks (code, numbers, punctuation), or custom text.")
        sub.setObjectName("MutedLabel")
        t_box.addWidget(title)
        t_box.addWidget(sub)
        hdr.addLayout(t_box)
        hdr.addStretch(1)

        self.adaptive_btn = QPushButton("Fix Weak Keys")
        self.adaptive_btn.clicked.connect(self.adaptive_requested.emit)
        self.load_txt_btn = QPushButton("Load .txt")
        self.load_txt_btn.clicked.connect(self._load_txt_file)
        self.paste_btn = QPushButton("Custom Text")
        self.paste_btn.clicked.connect(self._toggle_custom_editor)
        self.new_btn = QPushButton("New Drill")
        self.new_btn.setObjectName("PrimaryButton")
        self.new_btn.clicked.connect(self.generate_new)
        hdr.addWidget(self.adaptive_btn)
        hdr.addWidget(self.load_txt_btn)
        hdr.addWidget(self.paste_btn)
        hdr.addWidget(self.new_btn)
        root.addLayout(hdr)

        # Filter / Track Controls
        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Track:"))
        self.track_combo = QComboBox()
        self._populate_track_combo()
        self.track_combo.currentIndexChanged.connect(lambda _i: self.generate_new())
        ctrl.addWidget(self.track_combo)

        ctrl.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Words (random)", "words")
        self.mode_combo.addItem("Word pairs", "pairs")
        self.mode_combo.addItem("Short sentences", "sentences")
        self.mode_combo.addItem("Endless mode", "endless")
        self.mode_combo.currentIndexChanged.connect(lambda _i: self.generate_new())
        ctrl.addWidget(self.mode_combo)

        ctrl.addWidget(QLabel("Words:"))
        self.word_count_spin = QSpinBox()
        self.word_count_spin.setRange(10, 120)
        self.word_count_spin.setSingleStep(5)
        self.word_count_spin.setValue(30)
        self.word_count_spin.valueChanged.connect(lambda _v: self.generate_new())
        ctrl.addWidget(self.word_count_spin)

        self.caps_chk = QCheckBox("Capitals")
        self.punct_chk = QCheckBox("Punctuation")
        self.nums_chk = QCheckBox("Numbers")
        for c in (self.caps_chk, self.punct_chk, self.nums_chk):
            c.toggled.connect(lambda _v: self.generate_new())
            ctrl.addWidget(c)

        ctrl.addStretch(1)
        root.addLayout(ctrl)

        # Collapsible Custom Text Panel
        self.custom_panel = QWidget()
        c_lay = QVBoxLayout(self.custom_panel)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(6)
        self.custom_edit = QPlainTextEdit()
        self.custom_edit.setPlaceholderText("Paste custom practice text here...")
        self.custom_edit.setFixedHeight(90)
        c_btns = QHBoxLayout()
        self.saved_custom_combo = QComboBox()
        self.saved_custom_combo.addItem("-- Saved Custom Lessons --", "")
        self.saved_custom_combo.currentIndexChanged.connect(self._apply_saved_custom)
        apply_custom_btn = QPushButton("Practice This Text")
        apply_custom_btn.setObjectName("PrimaryButton")
        apply_custom_btn.clicked.connect(self._apply_custom_text)
        save_custom_btn = QPushButton("Save Lesson")
        save_custom_btn.clicked.connect(self._save_custom_lesson)
        c_btns.addWidget(self.saved_custom_combo, 1)
        c_btns.addWidget(save_custom_btn)
        c_btns.addWidget(apply_custom_btn)
        c_lay.addWidget(self.custom_edit)
        c_lay.addLayout(c_btns)
        self.custom_panel.setVisible(False)
        root.addWidget(self.custom_panel)

        self.metrics_bar = MetricsBarWidget()
        root.addWidget(self.metrics_bar)

        self.engine = TypingEngine()
        self.canvas = TypingCanvasWidget(self.engine, self.palette)
        self.canvas.keystroke_processed.connect(lambda _r: self._on_key())
        self.canvas.backspace_pressed.connect(self._on_key)
        self.canvas.session_completed.connect(self._on_complete)
        root.addWidget(self.canvas, 1)

        self.keyboard = VirtualKeyboardWidget(self.layout_id, self.palette)
        root.addWidget(self.keyboard)

        self.status_label = QLabel("Ready to practice.")
        self.status_label.setObjectName("MutedLabel")
        root.addWidget(self.status_label)

        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    def _populate_track_combo(self) -> None:
        current = self.track_combo.currentData()
        self.track_combo.blockSignals(True)
        self.track_combo.clear()
        for st in get_stages():
            self.track_combo.addItem(f"Row {st.stage_id}: {st.name}", f"stage:{st.stage_id}")
        self.track_combo.addItem("Track: Programming & Symbols", "track:code")
        self.track_combo.addItem("Track: Numbers & Numpad", "track:numbers")
        self.track_combo.addItem("Track: Punctuation Mastery", "track:punctuation")
        idx = self.track_combo.findData(current)
        if idx >= 0:
            self.track_combo.setCurrentIndex(idx)
        self.track_combo.blockSignals(False)

    def refresh_stages(self) -> None:
        self._populate_track_combo()

    def apply_settings(
        self,
        palette: ThemePalette,
        layout_id: str,
        allow_backspace: bool,
        stop_on_error: bool,
        hide_vk: bool,
        font_size: int,
        dyslexia_font: bool,
    ) -> None:
        self.palette = palette
        self.layout_id = layout_id
        self.allow_backspace = allow_backspace
        self.stop_on_error = stop_on_error
        self.hide_virtual_keyboard = hide_vk
        self.canvas.set_palette(palette)
        self.canvas.set_typing_font(font_size, dyslexia_font)
        self.engine.set_mode(allow_backspace, stop_on_error)
        self.keyboard.set_palette(palette)
        self.keyboard.set_layout(layout_id)
        self.keyboard.setVisible(not hide_vk)

    def load_custom_passage(self, text: str, label: str = "Custom Drill") -> None:
        """Load an arbitrary text (e.g. from adaptive weak-key generator) into practice."""
        self.engine.reset(text)
        self.engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.canvas.refresh_text()
        self.metrics_bar.reset()
        self.keyboard.set_numpad_visible(False)
        self.keyboard.set_target_char(self.engine.current_expected_char(), False)
        self.status_label.setText(label)
        self.canvas.setFocus()

    def set_saved_custom_texts(self, items: list[tuple[str, str]]) -> None:
        self._saved_custom_texts = {title: body for title, body in items}
        self.saved_custom_combo.blockSignals(True)
        self.saved_custom_combo.clear()
        self.saved_custom_combo.addItem("-- Saved Custom Lessons --", "")
        for title, _body in items:
            self.saved_custom_combo.addItem(title, title)
        self.saved_custom_combo.blockSignals(False)

    def generate_new(self) -> None:
        track = str(self.track_combo.currentData() or "stage:1")
        mode = str(self.mode_combo.currentData() or "words")
        is_stage = track.startswith("stage:")
        self.mode_combo.setEnabled(is_stage)
        self.word_count_spin.setEnabled(is_stage and mode != "endless")

        prefer_numpad = False
        if is_stage:
            stage_id = int(track.split(":")[1])
            prefer_numpad = stage_id == 6
            text = generate_practice_text(
                stage_id=stage_id,
                mode=mode,
                word_count=self.word_count_spin.value(),
                include_capitals=self.caps_chk.isChecked(),
                include_punctuation=self.punct_chk.isChecked(),
                include_numbers=self.nums_chk.isChecked(),
                layout_id=self.layout_id,
            )
        elif track == "track:code":
            text = random.choice(CODE_SNIPPETS_CORPUS)
        elif track == "track:numbers":
            prefer_numpad = True
            text = random.choice(NUMBERS_CORPUS)
        else:
            text = random.choice(PUNCTUATION_CORPUS)

        self.engine.reset(text)
        self.engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.canvas.refresh_text()
        self.metrics_bar.reset()
        self.keyboard.set_numpad_visible(prefer_numpad)
        self.keyboard.set_target_char(self.engine.current_expected_char(), prefer_numpad)
        self.status_label.setText(f"Loaded {self.track_combo.currentText()}.")

    def _toggle_custom_editor(self) -> None:
        self.custom_panel.setVisible(not self.custom_panel.isVisible())

    def _load_txt_file(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Open Practice Text File", "", "Text Files (*.txt);;All Files (*.*)"
        )
        if not path_str:
            return
        content = Path(path_str).read_text(encoding="utf-8", errors="ignore").strip()
        if content:
            self.custom_edit.setPlainText(content[:4000])
            self.custom_panel.setVisible(True)
            self.load_custom_passage(content[:4000], f"Loaded file: {Path(path_str).name}")

    def _apply_custom_text(self) -> None:
        text = self.custom_edit.toPlainText().strip()
        if text:
            self.load_custom_passage(text, "Custom text session active.")

    def _save_custom_lesson(self) -> None:
        text = self.custom_edit.toPlainText().strip()
        if not text:
            return
        title = " ".join(text.split()[:4])[:36] or "Custom Lesson"
        self._saved_custom_texts[title] = text
        if self.saved_custom_combo.findData(title) < 0:
            self.saved_custom_combo.addItem(title, title)
        self.custom_text_saved.emit(title, text)
        self.status_label.setText(f"Saved custom lesson '{title}'.")

    def _apply_saved_custom(self) -> None:
        title = str(self.saved_custom_combo.currentData() or "")
        if title and title in self._saved_custom_texts:
            body = self._saved_custom_texts[title]
            self.custom_edit.setPlainText(body)
            self.load_custom_passage(body, f"Saved lesson: {title}")

    def _on_tick(self) -> None:
        if self.engine.started and not self.engine.finished and not self.engine.paused:
            self.metrics_bar.update_metrics(self.engine.get_metrics())

    def _on_key(self) -> None:
        self.metrics_bar.update_metrics(self.engine.get_metrics())
        track = str(self.track_combo.currentData() or "")
        prefer_numpad = track in ("stage:6", "track:numbers")
        self.keyboard.set_target_char(self.engine.current_expected_char(), prefer_numpad)

    def _on_complete(self) -> None:
        snap = self.engine.get_metrics(live_smoothing=False)
        self.metrics_bar.update_metrics(snap)
        mode = str(self.mode_combo.currentData() or "words")
        self.session_recorded.emit({
            "kind": "practice",
            "track": str(self.track_combo.currentData() or "practice"),
            "snapshot": snap,
            "engine": self.engine,
        })
        if mode == "endless" and str(self.track_combo.currentData() or "").startswith("stage:"):
            self.generate_new()
            self.status_label.setText(
                f"Batch complete ({snap.net_wpm:.0f} WPM, {snap.accuracy:.1f}% acc) — keep going!"
            )
            self.canvas.setFocus()
        else:
            self.status_label.setText(generate_feedback_message(snap, self.engine, True, 0.0, 0.0))
