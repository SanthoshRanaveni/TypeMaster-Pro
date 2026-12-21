"""Curriculum Learn View: Tutorial, Row Test, and Practice Words per row/stage."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.curriculum import (
    CurriculumStage,
    evaluate_stage_result,
    generate_feedback_message,
    generate_row_test_text,
    get_stage,
    get_stages,
)
from app.core.engine import TypingEngine
from app.core.word_filter import generate_practice_text
from app.ui.styles import ThemePalette
from app.ui.widgets.metrics_bar import MetricsBarWidget
from app.ui.widgets.result_panel import ResultPanel
from app.ui.widgets.typing_widget import TypingCanvasWidget
from app.ui.widgets.virtual_keyboard import VirtualKeyboardWidget


class PlacementTestDialog(QDialog):
    """Quick 1-minute placement test to assess skill and unlock rows."""

    def __init__(self, palette: ThemePalette, layout_id: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Placement Test (1 Minute)")
        self.resize(860, 520)
        self.net_wpm_result = 0.0
        self.accuracy_result = 0.0
        self.completed = False

        passage = (
            "Touch typing turns ideas into clear text without looking down at the keyboard. "
            "Keep your wrists relaxed, rest on the home row, and focus on steady accuracy first. "
            "Once your fingers know every key by feel, speed rises naturally with practice."
        )
        self.engine = TypingEngine(passage)
        self.duration_sec = 60

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        hdr = QLabel("1-Minute Placement Test — Type as accurately and smoothly as you can")
        hdr.setObjectName("SectionTitle")
        lay.addWidget(hdr)

        self.metrics = MetricsBarWidget()
        self.metrics.reset(self.duration_sec)
        lay.addWidget(self.metrics)

        self.canvas = TypingCanvasWidget(self.engine, palette)
        self.canvas.keystroke_processed.connect(lambda _r: self._refresh())
        self.canvas.session_completed.connect(self._finish)
        lay.addWidget(self.canvas, 1)

        btns = QHBoxLayout()
        self.status = QLabel("Timer starts on your first keystroke.")
        self.status.setObjectName("MutedLabel")
        btns.addWidget(self.status)
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        done_btn = QPushButton("Finish Early")
        done_btn.setObjectName("PrimaryButton")
        done_btn.clicked.connect(self._finish)
        btns.addWidget(cancel_btn)
        btns.addWidget(done_btn)
        lay.addLayout(btns)

        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.canvas.setFocus()

    def _tick(self) -> None:
        if self.engine.started and not self.engine.finished:
            rem = max(0.0, self.duration_sec - self.engine.elapsed_seconds())
            self.metrics.update_metrics(self.engine.get_metrics(), time_override=rem)
            if rem <= 0.0:
                self._finish()

    def _refresh(self) -> None:
        rem = max(0.0, self.duration_sec - self.engine.elapsed_seconds())
        self.metrics.update_metrics(self.engine.get_metrics(), time_override=rem)

    def _finish(self) -> None:
        self._timer.stop()
        self.engine.force_finish()
        snap = self.engine.get_metrics(live_smoothing=False)
        self.net_wpm_result = snap.net_wpm
        self.accuracy_result = snap.accuracy
        self.completed = True
        self.accept()


class LearnView(QWidget):
    """Row-based curriculum view with Tutorial, Row Test, and Practice Words."""

    session_recorded = Signal(dict)  # Emits completed lesson/test payload for persistence

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.layout_id = "qwerty"
        self.hide_virtual_keyboard = False
        self.allow_backspace = True
        self.stop_on_error = False
        self.typing_font_size = 22
        self.dyslexia_font = False

        self.current_stage_id = 1
        self.current_step_idx = 0
        self.unlocked_stage_id = 1
        self.unlocked_steps: dict[int, int] = {1: 1}  # stage_id -> highest unlocked step index (Step 1 unlocked after intro)
        self.personal_bests: dict[int, float] = {}  # stage_id -> best net WPM

        self._build_ui()
        self._refresh_stage_buttons()
        self._load_stage(1)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header + Placement Test button
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Curriculum & Row Lessons")
        title.setObjectName("PageTitle")
        sub = QLabel("Master each keyboard row step by step: Tutorial → Row Test → Practice Words.")
        sub.setObjectName("MutedLabel")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch(1)

        self.placement_btn = QPushButton("Placement Test (Skip Ahead)")
        self.placement_btn.clicked.connect(self._open_placement_test)
        header.addWidget(self.placement_btn)
        root.addLayout(header)

        # Stage selector strip
        self.stage_strip = QHBoxLayout()
        self.stage_strip.setSpacing(8)
        self._stage_buttons: dict[int, QPushButton] = {}
        for st in get_stages():
            btn = QPushButton(f"{st.stage_id}. {st.name}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, sid=st.stage_id: self._load_stage(sid))
            self._stage_buttons[st.stage_id] = btn
            self.stage_strip.addWidget(btn)
        self.stage_strip.addStretch(1)
        root.addLayout(self.stage_strip)

        # Stage banner + tabs (A: Tutorial, B: Row Test, C: Practice Words)
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 1)

        self._build_tutorial_tab()
        self._build_row_test_tab()
        self._build_practice_tab()

    # ---------- TAB A: TUTORIAL ----------
    def _build_tutorial_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # Step pills row
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(48)
        pill_host = QWidget()
        self.step_pills_layout = QHBoxLayout(pill_host)
        self.step_pills_layout.setContentsMargins(0, 0, 0, 0)
        self.step_pills_layout.setSpacing(6)
        scroll.setWidget(pill_host)
        lay.addWidget(scroll)

        self.tut_stack = QStackedWidget()
        lay.addWidget(self.tut_stack, 1)

        # Page 0: Intro screen
        intro_card = QFrame()
        intro_card.setObjectName("Card")
        intro_lay = QVBoxLayout(intro_card)
        intro_lay.setContentsMargins(24, 22, 24, 22)
        intro_lay.setSpacing(12)

        self.intro_title = QLabel()
        self.intro_title.setObjectName("PageTitle")
        self.intro_body = QLabel()
        self.intro_body.setWordWrap(True)
        self.intro_body.setStyleSheet("font-size: 14px; line-height: 1.4;")

        fg_title = QLabel("Finger-to-Key Assignments")
        fg_title.setObjectName("SectionTitle")
        self.finger_guide_label = QLabel()
        self.finger_guide_label.setWordWrap(True)

        pos_title = QLabel("Posture & Technique")
        pos_title.setObjectName("SectionTitle")
        self.posture_label = QLabel()
        self.posture_label.setWordWrap(True)
        self.posture_label.setObjectName("MutedLabel")

        self.start_step1_btn = QPushButton("Start Step 1 →")
        self.start_step1_btn.setObjectName("PrimaryButton")
        self.start_step1_btn.setFixedWidth(180)
        self.start_step1_btn.clicked.connect(lambda: self._select_step(1))

        intro_lay.addWidget(self.intro_title)
        intro_lay.addWidget(self.intro_body)
        intro_lay.addSpacing(6)
        intro_lay.addWidget(fg_title)
        intro_lay.addWidget(self.finger_guide_label)
        intro_lay.addSpacing(6)
        intro_lay.addWidget(pos_title)
        intro_lay.addWidget(self.posture_label)
        intro_lay.addStretch(1)
        intro_lay.addWidget(self.start_step1_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        self.tut_stack.addWidget(intro_card)

        # Page 1: Active Drill
        drill_page = QWidget()
        d_lay = QVBoxLayout(drill_page)
        d_lay.setContentsMargins(0, 0, 0, 0)
        d_lay.setSpacing(10)

        top_bar = QHBoxLayout()
        self.step_instruction = QLabel()
        self.step_instruction.setWordWrap(True)
        self.step_instruction.setStyleSheet("font-size: 13px; font-weight: 600;")
        top_bar.addWidget(self.step_instruction, 1)

        self.tut_pause_btn = QPushButton("Pause")
        self.tut_pause_btn.clicked.connect(self._toggle_tut_pause)
        self.tut_retry_btn = QPushButton("Restart")
        self.tut_retry_btn.clicked.connect(lambda: self._select_step(self.current_step_idx))
        top_bar.addWidget(self.tut_pause_btn)
        top_bar.addWidget(self.tut_retry_btn)
        d_lay.addLayout(top_bar)

        self.tut_metrics = MetricsBarWidget()
        d_lay.addWidget(self.tut_metrics)

        self.tut_engine = TypingEngine()
        self.tut_canvas = TypingCanvasWidget(self.tut_engine, self.palette)
        self.tut_canvas.keystroke_processed.connect(lambda _r: self._on_tut_key())
        self.tut_canvas.backspace_pressed.connect(self._on_tut_key)
        self.tut_canvas.session_completed.connect(self._on_tut_complete)
        d_lay.addWidget(self.tut_canvas, 1)

        self.tut_keyboard = VirtualKeyboardWidget(self.layout_id, self.palette)
        d_lay.addWidget(self.tut_keyboard)
        self.tut_stack.addWidget(drill_page)

        # Page 2: Result screen
        self.tut_result = ResultPanel(self.layout_id, self.palette)
        self.tut_result.retry_clicked.connect(lambda: self._select_step(self.current_step_idx))
        self.tut_result.next_clicked.connect(self._advance_tut_step)
        self.tut_stack.addWidget(self.tut_result)

        self._tut_timer = QTimer(self)
        self._tut_timer.setInterval(150)
        self._tut_timer.timeout.connect(self._on_tut_tick)
        self._tut_timer.start()

        self.tabs.addTab(tab, "A) Tutorial")

    # ---------- TAB B: ROW TEST ----------
    def _build_row_test_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Test Duration:"))
        self.test_dur_combo = QComboBox()
        self.test_dur_combo.addItem("30 seconds", 30)
        self.test_dur_combo.addItem("1 minute", 60)
        self.test_dur_combo.addItem("2 minutes", 120)
        self.test_dur_combo.setCurrentIndex(1)
        self.test_dur_combo.currentIndexChanged.connect(lambda _i: self._reset_row_test())
        controls.addWidget(self.test_dur_combo)

        self.row_pb_label = QLabel("Personal Best: -- WPM")
        self.row_pb_label.setObjectName("MutedLabel")
        controls.addSpacing(14)
        controls.addWidget(self.row_pb_label)
        controls.addStretch(1)

        self.test_pause_btn = QPushButton("Pause")
        self.test_pause_btn.clicked.connect(self._toggle_test_pause)
        self.test_start_btn = QPushButton("New Test")
        self.test_start_btn.setObjectName("PrimaryButton")
        self.test_start_btn.clicked.connect(self._reset_row_test)
        controls.addWidget(self.test_pause_btn)
        controls.addWidget(self.test_start_btn)
        lay.addLayout(controls)

        self.test_stack = QStackedWidget()
        lay.addWidget(self.test_stack, 1)

        run_page = QWidget()
        r_lay = QVBoxLayout(run_page)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(10)

        self.test_metrics = MetricsBarWidget()
        r_lay.addWidget(self.test_metrics)

        self.test_engine = TypingEngine()
        self.test_canvas = TypingCanvasWidget(self.test_engine, self.palette)
        self.test_canvas.keystroke_processed.connect(lambda _r: self._on_test_key())
        self.test_canvas.backspace_pressed.connect(self._on_test_key)
        self.test_canvas.session_completed.connect(self._finish_row_test)
        r_lay.addWidget(self.test_canvas, 1)

        self.test_keyboard = VirtualKeyboardWidget(self.layout_id, self.palette)
        r_lay.addWidget(self.test_keyboard)
        self.test_stack.addWidget(run_page)

        self.test_result = ResultPanel(self.layout_id, self.palette)
        self.test_result.retry_clicked.connect(self._reset_row_test)
        self.test_result.next_clicked.connect(self._go_to_practice_tab)
        self.test_stack.addWidget(self.test_result)

        self._test_timer = QTimer(self)
        self._test_timer.setInterval(150)
        self._test_timer.timeout.connect(self._on_test_tick)
        self._test_timer.start()

        self.tabs.addTab(tab, "B) Row Test")

    # ---------- TAB C: PRACTICE WORDS ----------
    def _build_practice_tab(self) -> None:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Mode:"))
        self.prac_mode_combo = QComboBox()
        self.prac_mode_combo.addItem("Words (random)", "words")
        self.prac_mode_combo.addItem("Word pairs", "pairs")
        self.prac_mode_combo.addItem("Short sentences", "sentences")
        self.prac_mode_combo.addItem("Endless mode", "endless")
        self.prac_mode_combo.currentIndexChanged.connect(lambda _i: self._reset_practice())
        controls.addWidget(self.prac_mode_combo)

        controls.addWidget(QLabel("Words:"))
        self.prac_count_spin = QSpinBox()
        self.prac_count_spin.setRange(10, 120)
        self.prac_count_spin.setSingleStep(5)
        self.prac_count_spin.setValue(25)
        self.prac_count_spin.valueChanged.connect(lambda _v: self._reset_practice())
        controls.addWidget(self.prac_count_spin)

        self.prac_caps_chk = QCheckBox("Capitals")
        self.prac_punct_chk = QCheckBox("Punctuation")
        self.prac_nums_chk = QCheckBox("Numbers")
        for chk in (self.prac_caps_chk, self.prac_punct_chk, self.prac_nums_chk):
            chk.toggled.connect(lambda _v: self._reset_practice())
            controls.addWidget(chk)

        controls.addStretch(1)
        self.prac_new_btn = QPushButton("Generate New")
        self.prac_new_btn.setObjectName("PrimaryButton")
        self.prac_new_btn.clicked.connect(self._reset_practice)
        controls.addWidget(self.prac_new_btn)
        lay.addLayout(controls)

        self.prac_metrics = MetricsBarWidget()
        lay.addWidget(self.prac_metrics)

        self.prac_engine = TypingEngine()
        self.prac_canvas = TypingCanvasWidget(self.prac_engine, self.palette)
        self.prac_canvas.keystroke_processed.connect(lambda _r: self._on_prac_key())
        self.prac_canvas.backspace_pressed.connect(self._on_prac_key)
        self.prac_canvas.session_completed.connect(self._on_prac_complete)
        lay.addWidget(self.prac_canvas, 1)

        self.prac_keyboard = VirtualKeyboardWidget(self.layout_id, self.palette)
        lay.addWidget(self.prac_keyboard)

        self.prac_status = QLabel("Practice words filtered from the bundled 10,000+ word list.")
        self.prac_status.setObjectName("MutedLabel")
        lay.addWidget(self.prac_status)

        self._prac_timer = QTimer(self)
        self._prac_timer.setInterval(150)
        self._prac_timer.timeout.connect(self._on_prac_tick)
        self._prac_timer.start()

        self.tabs.addTab(tab, "C) Practice Words")

    # ---------- PUBLIC CONFIG SYNC ----------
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
        """Apply theme, layout, typing rules, and accessibility settings."""
        self.palette = palette
        self.layout_id = layout_id
        self.allow_backspace = allow_backspace
        self.stop_on_error = stop_on_error
        self.hide_virtual_keyboard = hide_vk
        self.typing_font_size = font_size
        self.dyslexia_font = dyslexia_font

        for canvas in (self.tut_canvas, self.test_canvas, self.prac_canvas):
            canvas.set_palette(palette)
            canvas.set_typing_font(font_size, dyslexia_font)
        for eng in (self.tut_engine, self.test_engine, self.prac_engine):
            eng.set_mode(allow_backspace, stop_on_error)
        for kb in (self.tut_keyboard, self.test_keyboard, self.prac_keyboard):
            kb.set_palette(palette)
            kb.set_layout(layout_id)
            kb.setVisible(not hide_vk)
        self.tut_result.set_palette(palette)
        self.tut_result.set_layout_id(layout_id)
        self.test_result.set_palette(palette)
        self.test_result.set_layout_id(layout_id)

    def refresh_stages(self) -> None:
        """Rebuild stage selector buttons when curriculum expands or unlocks change."""
        while self.stage_strip.count():
            item = self.stage_strip.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._stage_buttons.clear()
        for st in get_stages():
            btn = QPushButton(f"{st.stage_id}. {st.name}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, sid=st.stage_id: self._load_stage(sid))
            self._stage_buttons[st.stage_id] = btn
            self.stage_strip.addWidget(btn)
        self.stage_strip.addStretch(1)
        self._refresh_stage_buttons()

    def load_profile_progress(
        self, progress_map: dict[str, dict], personal_bests: dict[int, float]
    ) -> None:
        """Restore unlocked stages, steps, and personal bests for the active profile."""
        self.personal_bests = dict(personal_bests)
        self.unlocked_stage_id = 1
        self.unlocked_steps = {1: 1}
        stages = get_stages()
        for st in stages:
            max_step = 1
            all_passed = True
            for idx, step in enumerate(st.steps):
                if step.is_intro:
                    continue
                row = progress_map.get(step.step_id)
                if row and row.get("completed"):
                    max_step = max(max_step, min(len(st.steps) - 1, idx + 1))
                else:
                    all_passed = False
            if st.stage_id <= self.unlocked_stage_id:
                self.unlocked_steps[st.stage_id] = max_step
            if all_passed and st.stage_id + 1 <= len(stages):
                self.unlocked_stage_id = max(self.unlocked_stage_id, st.stage_id + 1)
                self.unlocked_steps.setdefault(st.stage_id + 1, 1)
            if st.stage_id in personal_bests and st.stage_id + 1 <= len(stages):
                self.unlocked_stage_id = max(self.unlocked_stage_id, st.stage_id + 1)
                self.unlocked_steps.setdefault(st.stage_id + 1, 1)
        self._refresh_stage_buttons()
        self._load_stage(min(self.current_stage_id, self.unlocked_stage_id))

    def _refresh_stage_buttons(self) -> None:
        for sid, btn in self._stage_buttons.items():
            unlocked = sid <= self.unlocked_stage_id
            btn.setEnabled(unlocked)
            if sid == self.current_stage_id:
                btn.setObjectName("PrimaryButton")
            else:
                btn.setObjectName("")
            btn.setText(f"{sid}. {get_stage(sid).name}" + ("" if unlocked else " 🔒"))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _load_stage(self, stage_id: int) -> None:
        self.current_stage_id = stage_id
        stage: CurriculumStage = get_stage(stage_id)
        self._refresh_stage_buttons()

        # Populate Intro
        self.intro_title.setText(stage.intro_title)
        self.intro_body.setText(stage.intro_body)
        self.finger_guide_label.setText("\n".join(stage.finger_guide))
        self.posture_label.setText("\n".join(f"• {tip}" for tip in stage.posture_tips))

        # Populate step pills
        self._rebuild_step_pills(stage)
        self._select_step(0)

        # Configure numpad visibility for Stage 6
        for kb in (self.tut_keyboard, self.test_keyboard, self.prac_keyboard):
            kb.set_numpad_visible(stage.prefer_numpad)

        self._reset_row_test()
        self._reset_practice()

    def _rebuild_step_pills(self, stage: CurriculumStage) -> None:
        while self.step_pills_layout.count():
            item = self.step_pills_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        max_unlocked = self.unlocked_steps.get(stage.stage_id, 1)
        for idx, step in enumerate(stage.steps):
            btn = QPushButton(step.title)
            btn.setEnabled(idx <= max_unlocked)
            if idx == self.current_step_idx:
                btn.setObjectName("PrimaryButton")
            btn.clicked.connect(lambda _c=False, i=idx: self._select_step(i))
            self.step_pills_layout.addWidget(btn)
        self.step_pills_layout.addStretch(1)

    def _select_step(self, step_idx: int) -> None:
        stage = get_stage(self.current_stage_id)
        step_idx = max(0, min(step_idx, len(stage.steps) - 1))
        self.current_step_idx = step_idx
        self._rebuild_step_pills(stage)

        step = stage.steps[step_idx]
        if step.is_intro:
            self.tut_stack.setCurrentIndex(0)
            return

        self.step_instruction.setText(
            f"{step.title}  —  {step.instruction}  (Goal: ≥{step.min_accuracy:.0f}% acc, ≥{step.min_wpm:.0f} WPM)"
        )
        self.tut_engine.reset(step.drill_text)
        self.tut_engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.tut_canvas.refresh_text()
        self.tut_metrics.reset()
        self.tut_pause_btn.setText("Pause")
        self.tut_keyboard.set_numpad_visible(stage.prefer_numpad)
        self.tut_keyboard.set_target_char(self.tut_engine.current_expected_char(), stage.prefer_numpad)
        self.tut_stack.setCurrentIndex(1)
        self.tut_canvas.setFocus()

    def _toggle_tut_pause(self) -> None:
        if not self.tut_engine.started or self.tut_engine.finished:
            return
        if self.tut_engine.paused:
            self.tut_engine.resume()
            self.tut_pause_btn.setText("Pause")
            self.tut_canvas.setFocus()
        else:
            self.tut_engine.pause()
            self.tut_pause_btn.setText("Resume")
        self.tut_canvas.update()

    def _on_tut_tick(self) -> None:
        if self.tut_engine.started and not self.tut_engine.finished and not self.tut_engine.paused:
            self.tut_metrics.update_metrics(self.tut_engine.get_metrics())

    def _on_tut_key(self) -> None:
        stage = get_stage(self.current_stage_id)
        self.tut_metrics.update_metrics(self.tut_engine.get_metrics())
        self.tut_keyboard.set_target_char(self.tut_engine.current_expected_char(), stage.prefer_numpad)

    def _on_tut_complete(self) -> None:
        stage = get_stage(self.current_stage_id)
        step = stage.steps[self.current_step_idx]
        snap = self.tut_engine.get_metrics(live_smoothing=False)
        passed, stars = evaluate_stage_result(snap, step.min_wpm, step.min_accuracy)
        feedback = generate_feedback_message(snap, self.tut_engine, passed, step.min_wpm, step.min_accuracy)

        if passed:
            cur_max = self.unlocked_steps.get(stage.stage_id, 1)
            if self.current_step_idx + 1 > cur_max and self.current_step_idx + 1 < len(stage.steps):
                self.unlocked_steps[stage.stage_id] = self.current_step_idx + 1
            elif self.current_step_idx == len(stage.steps) - 1:
                if stage.stage_id + 1 in {s.stage_id for s in get_stages()}:
                    self.unlocked_stage_id = max(self.unlocked_stage_id, stage.stage_id + 1)
                    self.unlocked_steps.setdefault(stage.stage_id + 1, 1)
            self._rebuild_step_pills(stage)
            self._refresh_stage_buttons()

        has_next = self.current_step_idx + 1 < len(stage.steps)
        self.tut_result.show_result(
            snap,
            self.tut_engine,
            passed,
            stars,
            feedback,
            show_next=True,
            next_label="Next Step →" if has_next else "Take Row Test →",
            show_numpad=stage.prefer_numpad,
        )
        self.tut_stack.setCurrentIndex(2)
        self.session_recorded.emit({
            "kind": "lesson",
            "stage_id": stage.stage_id,
            "lesson_id": step.step_id,
            "passed": passed,
            "stars": stars,
            "snapshot": snap,
            "engine": self.tut_engine,
        })

    def _advance_tut_step(self) -> None:
        stage = get_stage(self.current_stage_id)
        if self.current_step_idx + 1 < len(stage.steps):
            self._select_step(self.current_step_idx + 1)
        else:
            self.tabs.setCurrentIndex(1)

    # ---------- ROW TEST LOGIC ----------
    def _reset_row_test(self) -> None:
        stage = get_stage(self.current_stage_id)
        dur = int(self.test_dur_combo.currentData() or 60)
        text = generate_row_test_text(stage.stage_id, dur, self.layout_id)
        self.test_engine.reset(text)
        self.test_engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.test_canvas.refresh_text()
        self.test_metrics.reset(dur)
        self.test_pause_btn.setText("Pause")
        self.test_keyboard.set_numpad_visible(stage.prefer_numpad)
        self.test_keyboard.set_target_char(self.test_engine.current_expected_char(), stage.prefer_numpad)
        pb = self.personal_bests.get(stage.stage_id)
        self.row_pb_label.setText(f"Personal Best: {pb:.1f} WPM" if pb is not None else "Personal Best: -- WPM")
        self.test_stack.setCurrentIndex(0)
        if self.tabs.currentIndex() == 1:
            self.test_canvas.setFocus()

    def _toggle_test_pause(self) -> None:
        if not self.test_engine.started or self.test_engine.finished:
            return
        if self.test_engine.paused:
            self.test_engine.resume()
            self.test_pause_btn.setText("Pause")
            self.test_canvas.setFocus()
        else:
            self.test_engine.pause()
            self.test_pause_btn.setText("Resume")
        self.test_canvas.update()

    def _on_test_tick(self) -> None:
        if self.test_engine.started and not self.test_engine.finished and not self.test_engine.paused:
            dur = int(self.test_dur_combo.currentData() or 60)
            rem = max(0.0, dur - self.test_engine.elapsed_seconds())
            self.test_metrics.update_metrics(self.test_engine.get_metrics(), time_override=rem)
            if rem <= 0.0:
                self._finish_row_test()

    def _on_test_key(self) -> None:
        stage = get_stage(self.current_stage_id)
        dur = int(self.test_dur_combo.currentData() or 60)
        rem = max(0.0, dur - self.test_engine.elapsed_seconds())
        self.test_metrics.update_metrics(self.test_engine.get_metrics(), time_override=rem)
        self.test_keyboard.set_target_char(self.test_engine.current_expected_char(), stage.prefer_numpad)

    def _finish_row_test(self) -> None:
        if self.test_stack.currentIndex() == 1:
            return
        self.test_engine.force_finish()
        stage = get_stage(self.current_stage_id)
        snap = self.test_engine.get_metrics(live_smoothing=False)
        passed, stars = evaluate_stage_result(snap, stage.min_wpm, stage.min_accuracy)
        feedback = generate_feedback_message(snap, self.test_engine, passed, stage.min_wpm, stage.min_accuracy)

        prev_pb = self.personal_bests.get(stage.stage_id, 0.0)
        pb_text = ""
        if snap.net_wpm > prev_pb and snap.net_wpm > 0:
            self.personal_bests[stage.stage_id] = snap.net_wpm
            pb_text = f"New Personal Best: {snap.net_wpm:.1f} WPM!"
            self.row_pb_label.setText(f"Personal Best: {snap.net_wpm:.1f} WPM")

        if passed and stage.stage_id + 1 in {s.stage_id for s in get_stages()}:
            self.unlocked_stage_id = max(self.unlocked_stage_id, stage.stage_id + 1)
            self.unlocked_steps.setdefault(stage.stage_id + 1, 1)
            self._refresh_stage_buttons()

        self.test_result.show_result(
            snap,
            self.test_engine,
            passed,
            stars,
            feedback,
            personal_best_text=pb_text,
            show_next=True,
            next_label="Practice Words →",
            show_numpad=stage.prefer_numpad,
        )
        self.test_stack.setCurrentIndex(1)
        self.session_recorded.emit({
            "kind": "row_test",
            "stage_id": stage.stage_id,
            "duration_sec": int(self.test_dur_combo.currentData() or 60),
            "passed": passed,
            "stars": stars,
            "snapshot": snap,
            "engine": self.test_engine,
        })

    def _go_to_practice_tab(self) -> None:
        self.tabs.setCurrentIndex(2)

    # ---------- PRACTICE WORDS LOGIC ----------
    def _reset_practice(self) -> None:
        stage = get_stage(self.current_stage_id)
        mode = str(self.prac_mode_combo.currentData() or "words")
        self.prac_count_spin.setEnabled(mode != "endless")
        text = generate_practice_text(
            stage_id=stage.stage_id,
            mode=mode,
            word_count=self.prac_count_spin.value(),
            include_capitals=self.prac_caps_chk.isChecked(),
            include_punctuation=self.prac_punct_chk.isChecked(),
            include_numbers=self.prac_nums_chk.isChecked(),
            layout_id=self.layout_id,
        )
        self.prac_engine.reset(text)
        self.prac_engine.set_mode(self.allow_backspace, self.stop_on_error)
        self.prac_canvas.refresh_text()
        self.prac_metrics.reset()
        self.prac_keyboard.set_numpad_visible(stage.prefer_numpad)
        self.prac_keyboard.set_target_char(self.prac_engine.current_expected_char(), stage.prefer_numpad)
        self.prac_status.setText(f"Stage {stage.stage_id} ({stage.name}) — {self.prac_mode_combo.currentText()}")
        if self.tabs.currentIndex() == 2:
            self.prac_canvas.setFocus()

    def _on_prac_tick(self) -> None:
        if self.prac_engine.started and not self.prac_engine.finished and not self.prac_engine.paused:
            self.prac_metrics.update_metrics(self.prac_engine.get_metrics())

    def _on_prac_key(self) -> None:
        stage = get_stage(self.current_stage_id)
        self.prac_metrics.update_metrics(self.prac_engine.get_metrics())
        self.prac_keyboard.set_target_char(self.prac_engine.current_expected_char(), stage.prefer_numpad)

    def _on_prac_complete(self) -> None:
        mode = str(self.prac_mode_combo.currentData() or "words")
        snap = self.prac_engine.get_metrics(live_smoothing=False)
        self.prac_metrics.update_metrics(snap)
        self.session_recorded.emit({
            "kind": "practice",
            "stage_id": self.current_stage_id,
            "mode": mode,
            "snapshot": snap,
            "engine": self.prac_engine,
        })
        if mode == "endless":
            self._reset_practice()
            self.prac_status.setText(
                f"Endless batch finished ({snap.net_wpm:.0f} WPM, {snap.accuracy:.1f}% acc) — new words loaded!"
            )
        else:
            msg = generate_feedback_message(snap, self.prac_engine, True, 0.0, 0.0)
            self.prac_status.setText(msg)

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 0 and self.tut_stack.currentIndex() == 1:
            self.tut_canvas.setFocus()
        elif idx == 1 and self.test_stack.currentIndex() == 0:
            self.test_canvas.setFocus()
        elif idx == 2:
            self.prac_canvas.setFocus()

    def _open_placement_test(self) -> None:
        dlg = PlacementTestDialog(self.palette, self.layout_id, self)
        if dlg.exec() and dlg.completed:
            wpm = dlg.net_wpm_result
            acc = dlg.accuracy_result
            stages = get_stages()
            max_id = max(s.stage_id for s in stages)
            # Unlock stages proportional to verified placement speed & accuracy
            if acc >= 88.0:
                if wpm >= 50:
                    target = max_id
                elif wpm >= 38:
                    target = min(max_id, 5)
                elif wpm >= 28:
                    target = min(max_id, 4)
                elif wpm >= 20:
                    target = min(max_id, 3)
                elif wpm >= 14:
                    target = min(max_id, 2)
                else:
                    target = 1
                self.unlocked_stage_id = max(self.unlocked_stage_id, target)
                for sid in range(1, target + 1):
                    st = get_stage(sid)
                    self.unlocked_steps[sid] = len(st.steps) - 1
                self._refresh_stage_buttons()
                self._load_stage(target)
