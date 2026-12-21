"""Main application window coordinating persistence, profiles, sounds, ergonomics, and all views."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.assets.icon import create_app_icon, create_app_pixmap
from app.assets.sounds import SoundManager
from app.core.adaptive import generate_adaptive_drill
from app.core.engine import KeystrokeResult, TypingEngine
from app.core.gamification import evaluate_badges
from app.core.metrics import MetricsSnapshot
from app.data.db import Database
from app.ui.styles import ThemePalette, build_stylesheet, get_palette
from app.ui.views.certificates_view import CertificatesView
from app.ui.views.dashboard_view import DashboardView
from app.ui.views.games_view import GamesView
from app.ui.views.learn_view import LearnView
from app.ui.views.onboarding_dialog import OnboardingDialog, ProfileManagerDialog
from app.ui.views.practice_view import PracticeView
from app.ui.views.settings_view import PostureTipDialog, SettingsView
from app.ui.views.stats_view import StatsView
from app.ui.views.tests_view import TestsView


NAV_ITEMS = [
    ("dashboard", "🏠  Dashboard"),
    ("learn", "🎓  Learn"),
    ("tests", "⏱️  Speed Tests"),
    ("practice", "✍️  Practice"),
    ("games", "🎮  Arcade"),
    ("stats", "📊  Analytics"),
    ("certificates", "📜  Certificates"),
    ("settings", "⚙️  Settings"),
]


class MainWindow(QMainWindow):
    """Primary desktop window for TypeMaster Pro."""

    def __init__(self, db: Database | None = None, skip_onboarding: bool = False) -> None:
        super().__init__()
        self.db = db or Database()
        self.setWindowTitle("TypeMaster Pro")
        self.setWindowIcon(create_app_icon())
        self.resize(1280, 860)
        self.setMinimumSize(1040, 700)

        self.settings = self.db.get_all_settings(0)
        self.palette: ThemePalette = get_palette(
            str(self.settings.get("theme", "dark")),
            bool(self.settings.get("colorblind", False)),
        )
        self.setStyleSheet(build_stylesheet(self.palette))

        self.sound_manager = SoundManager()

        # First-run onboarding when no profiles exist yet
        if (
            not skip_onboarding
            and not self.db.get_global_setting("onboarding_done", False)
            and not self.db.list_profiles()
        ):
            dlg = OnboardingDialog(self.db, self.palette, self)
            if dlg.exec():
                self.settings = self.db.get_all_settings(0)

        self.active_profile = self.db.ensure_default_profile()
        self.active_profile_id = int(self.active_profile["id"])

        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Left sidebar
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(232)
        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setContentsMargins(14, 20, 14, 16)
        side_layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(create_app_pixmap(36))
        logo_lbl.setFixedSize(36, 36)
        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(1)
        brand = QLabel("TypeMaster Pro")
        brand.setObjectName("BrandTitle")
        brand_sub = QLabel("OFFLINE STUDIO")
        brand_sub.setObjectName("BrandSubtitle")
        brand_txt.addWidget(brand)
        brand_txt.addWidget(brand_sub)
        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_txt)
        brand_row.addStretch(1)
        side_layout.addLayout(brand_row)
        side_layout.addSpacing(16)

        self._nav_buttons: dict[str, QPushButton] = {}
        self.stack = QStackedWidget()
        self._pages: dict[str, QWidget] = {}

        for key, label in NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate_to(k))
            side_layout.addWidget(btn)
            self._nav_buttons[key] = btn

        side_layout.addStretch(1)

        self.profile_btn = QPushButton()
        self.profile_btn.setObjectName("ProfilePill")
        self.profile_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.profile_btn.clicked.connect(self.open_profile_manager)
        side_layout.addWidget(self.profile_btn)

        outer.addWidget(self.sidebar)
        outer.addWidget(self.stack, 1)

        # Core Views
        layout_id = str(self.settings.get("layout_id", "qwerty"))
        self.dashboard_view = DashboardView(self.db, self.palette, layout_id)
        self.learn_view = LearnView(self.palette)
        self.tests_view = TestsView(self.palette)
        self.practice_view = PracticeView(self.palette)
        self.games_view = GamesView(self.db, self.palette)
        self.stats_view = StatsView(self.db, self.palette, layout_id)
        self.certificates_view = CertificatesView(self.db, self.palette)
        self.settings_view = SettingsView(self.db, self.settings)

        # Signals
        self.dashboard_view.continue_learning_clicked.connect(lambda: self.navigate_to("learn"))
        self.dashboard_view.speed_test_clicked.connect(lambda: self.navigate_to("tests"))
        self.dashboard_view.switch_profile_clicked.connect(self.open_profile_manager)
        self.dashboard_view.fix_weak_keys_clicked.connect(self.launch_adaptive_weak_keys)
        self.learn_view.session_recorded.connect(self._on_session_recorded)
        self.tests_view.session_recorded.connect(self._on_session_recorded)
        self.tests_view.certificate_requested.connect(self._on_certificate_requested)
        self.practice_view.session_recorded.connect(self._on_session_recorded)
        self.practice_view.custom_text_saved.connect(self._on_custom_text_saved)
        self.practice_view.adaptive_requested.connect(self.launch_adaptive_weak_keys)
        self.games_view.game_score_recorded.connect(self._on_game_score_recorded)
        self.settings_view.settings_changed.connect(self._on_settings_changed)
        self.settings_view.profile_updated.connect(self._load_active_profile_state)
        self.settings_view.profile_imported.connect(self._on_profile_imported)
        self.settings_view.manage_profiles_clicked.connect(self.open_profile_manager)

        # Wire keystroke sound feedback to all typing canvases
        for canvas in (
            self.learn_view.tut_canvas,
            self.learn_view.test_canvas,
            self.learn_view.prac_canvas,
            self.tests_view.canvas,
            self.practice_view.canvas,
            self.games_view.gr_canvas,
        ):
            canvas.keystroke_processed.connect(self._play_key_sound)
            canvas.session_completed.connect(lambda: self.sound_manager.play("complete"))

        for key, label in NAV_ITEMS:
            if key == "dashboard":
                page: QWidget = self.dashboard_view
            elif key == "learn":
                page = self.learn_view
            elif key == "tests":
                page = self.tests_view
            elif key == "practice":
                page = self.practice_view
            elif key == "games":
                page = self.games_view
            elif key == "stats":
                page = self.stats_view
            elif key == "certificates":
                page = self.certificates_view
            else:
                page = self.settings_view
            self._pages[key] = page
            self.stack.addWidget(page)

        # Ergonomics break reminder timer
        self._break_timer = QTimer(self)
        self._break_timer.timeout.connect(self._show_break_reminder)

        self._apply_all_settings()
        self._load_active_profile_state()
        self._restore_paused_sessions()
        self.navigate_to("dashboard")

    def _play_key_sound(self, result: KeystrokeResult) -> None:
        self.sound_manager.play("click" if result.is_correct else "error")

    def _on_settings_changed(self, updated: dict) -> None:
        self.settings = dict(updated)
        for k, v in self.settings.items():
            self.db.save_setting(k, v, profile_id=0)
        self._apply_all_settings()

    def _apply_all_settings(self) -> None:
        self.palette = get_palette(
            str(self.settings.get("theme", "dark")),
            bool(self.settings.get("colorblind", False)),
        )
        self.setStyleSheet(build_stylesheet(self.palette))
        layout_id = str(self.settings.get("layout_id", "qwerty"))
        allow_bs = bool(self.settings.get("allow_backspace", True))
        stop_err = bool(self.settings.get("stop_on_error", False))
        hide_vk = bool(self.settings.get("hide_virtual_keyboard", False))
        font_sz = int(self.settings.get("font_size", 22))
        dys_font = bool(self.settings.get("dyslexia_font", False))

        self.sound_manager.set_config(
            bool(self.settings.get("sound_enabled", True)),
            int(self.settings.get("sound_volume", 65)),
        )

        break_mins = int(self.settings.get("break_reminder_minutes", 20))
        if break_mins > 0:
            self._break_timer.start(break_mins * 60 * 1000)
        else:
            self._break_timer.stop()

        self.dashboard_view.apply_settings(self.palette, layout_id)
        self.stats_view.apply_settings(self.palette, layout_id)
        self.learn_view.apply_settings(
            self.palette, layout_id, allow_bs, stop_err, hide_vk, font_sz, dys_font
        )
        self.tests_view.apply_settings(
            self.palette, layout_id, allow_bs, stop_err, font_sz, dys_font
        )
        self.practice_view.apply_settings(
            self.palette, layout_id, allow_bs, stop_err, hide_vk, font_sz, dys_font
        )
        self.games_view.apply_settings(self.palette, font_sz, dys_font)

    def _show_break_reminder(self) -> None:
        dlg = PostureTipDialog(is_break=True, parent=self)
        dlg.snooze_requested.connect(lambda: self._break_timer.start(5 * 60 * 1000))
        dlg.exec()

    def _load_active_profile_state(self) -> None:
        self.active_profile = self.db.get_profile(self.active_profile_id) or self.db.ensure_default_profile()
        self.active_profile_id = int(self.active_profile["id"])
        self.db.set_global_setting("active_profile_id", self.active_profile_id)

        self.profile_btn.setText(
            f"{self.active_profile['avatar']}  {self.active_profile['name']} (Lv {self.active_profile['level']})"
        )
        prog_map = self.db.get_lesson_progress_map(self.active_profile_id)
        pbs = self.db.get_row_personal_bests(self.active_profile_id)
        self.learn_view.load_profile_progress(prog_map, pbs)

        customs = [(c["title"], c["content"]) for c in self.db.list_custom_texts(self.active_profile_id)]
        self.practice_view.set_saved_custom_texts(customs)

        self.dashboard_view.refresh(self.active_profile_id)
        self.stats_view.refresh(self.active_profile_id)
        self.certificates_view.refresh(self.active_profile_id)
        self.games_view.refresh(self.active_profile_id)
        self.settings_view.load_profile(self.active_profile_id)

    def open_profile_manager(self) -> None:
        dlg = ProfileManagerDialog(self.db, self.active_profile_id, self)
        if dlg.exec():
            self.active_profile_id = dlg.selected_profile_id
            self._load_active_profile_state()

    def _on_profile_imported(self, new_pid: int) -> None:
        self.active_profile_id = new_pid
        self._load_active_profile_state()

    def _on_custom_text_saved(self, title: str, content: str) -> None:
        self.db.save_custom_text(self.active_profile_id, title, content)

    def _on_session_recorded(self, payload: dict) -> None:
        snap: MetricsSnapshot = payload["snapshot"]
        eng: TypingEngine = payload["engine"]
        kind = str(payload.get("kind", "practice"))
        stage_id = int(payload.get("stage_id", 0))
        duration = float(payload.get("duration_sec", payload.get("duration_seconds", snap.elapsed_seconds)))
        passed = bool(payload.get("passed", True))
        stars = int(payload.get("stars", 0))

        if kind == "lesson":
            self.db.record_lesson_attempt(
                self.active_profile_id,
                stage_id,
                str(payload["lesson_id"]),
                snap,
                passed,
                stars,
            )

        self.db.record_test_result(
            self.active_profile_id,
            kind,
            stage_id,
            duration,
            snap,
            passed=passed,
            stars=stars,
            notes=str(payload.get("notes", "")),
        )
        self.db.record_engine_key_stats(self.active_profile_id, eng)

        xp_gain = max(10, int(snap.correct_keystrokes * 0.4 + (25 if passed else 5)))
        self.db.update_streak_and_xp(self.active_profile_id, xp_gain)
        new_badges = evaluate_badges(self.db, self.active_profile_id, snapshot=snap)
        if new_badges:
            names = ", ".join(f"{b.icon} {b.title}" for b in new_badges)
            self.statusBar().showMessage(f"Badge Unlocked: {names}", 6000)

        self.active_profile = self.db.get_profile(self.active_profile_id) or self.active_profile
        self.profile_btn.setText(
            f"{self.active_profile['avatar']}  {self.active_profile['name']} (Lv {self.active_profile['level']})"
        )
        self.dashboard_view.refresh(self.active_profile_id)
        self.stats_view.refresh(self.active_profile_id)

    def _on_game_score_recorded(
        self, game_mode: str, score: int, net_wpm: float, accuracy: float
    ) -> None:
        snap = MetricsSnapshot(
            gross_wpm=float(score),
            net_wpm=net_wpm,
            cpm=net_wpm * 5.0,
            accuracy=accuracy,
            error_count=0,
            uncorrected_errors=0,
            elapsed_seconds=30.0,
            consistency=100.0,
            total_keystrokes=max(10, score // 2),
            correct_keystrokes=max(10, score // 2),
            progress_ratio=1.0,
        )
        self.db.record_test_result(
            self.active_profile_id, game_mode, 0, 30.0, snap, passed=True, stars=3
        )
        xp_gain = max(15, score // 4)
        self.db.update_streak_and_xp(self.active_profile_id, xp_gain)
        new_badges = evaluate_badges(self.db, self.active_profile_id, snapshot=None, game_score=score)
        if new_badges:
            names = ", ".join(f"{b.icon} {b.title}" for b in new_badges)
            self.statusBar().showMessage(f"Badge Unlocked: {names}", 6000)
        self.active_profile = self.db.get_profile(self.active_profile_id) or self.active_profile
        self.profile_btn.setText(
            f"{self.active_profile['avatar']}  {self.active_profile['name']} (Lv {self.active_profile['level']})"
        )
        self.dashboard_view.refresh(self.active_profile_id)
        self.stats_view.refresh(self.active_profile_id)

    def launch_adaptive_weak_keys(self) -> None:
        """Generate an adaptive drill from weak keys/bigrams and open Practice Studio."""
        drill_text, weak_keys, slow_bigrams = generate_adaptive_drill(
            self.db, self.active_profile_id
        )
        keys_str = ", ".join(weak_keys[:4])
        bg_str = ", ".join(slow_bigrams[:3])
        self.practice_view.load_custom_passage(
            drill_text,
            f"Adaptive Weak-Key Drill — Targeting keys [{keys_str}] & transitions [{bg_str}]",
        )
        self.navigate_to("practice")

    def _on_certificate_requested(self, payload: dict) -> None:
        self.certificates_view.load_from_test_payload(str(self.active_profile["name"]), payload)
        self.navigate_to("certificates")

    def navigate_to(self, key: str) -> None:
        """Switch active view and highlight corresponding sidebar item."""
        if key not in self._pages:
            return
        if key == "dashboard":
            self.dashboard_view.refresh(self.active_profile_id)
        elif key == "stats":
            self.stats_view.refresh(self.active_profile_id)
        elif key == "certificates":
            self.certificates_view.refresh(self.active_profile_id)
        elif key == "settings":
            self.settings_view.load_profile(self.active_profile_id)
        self.stack.setCurrentWidget(self._pages[key])
        for k, btn in self._nav_buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _save_paused_sessions(self) -> None:
        # Save unfinished active speed test or tutorial session for resume-on-reopen
        if self.tests_view.engine.started and not self.tests_view.engine.finished:
            self.tests_view.engine.pause()
            self.db.save_setting(
                "paused_test_session",
                self.tests_view.engine.snapshot_state(),
                profile_id=self.active_profile_id,
            )
        else:
            self.db.save_setting("paused_test_session", None, profile_id=self.active_profile_id)

    def _restore_paused_sessions(self) -> None:
        saved = self.db.get_all_settings(self.active_profile_id).get("paused_test_session")
        if isinstance(saved, dict) and saved.get("target_text") and not saved.get("finished"):
            self.tests_view.engine.restore_state(saved)
            self.tests_view.engine.pause()
            self.tests_view.canvas.refresh_text()
            self.tests_view.pause_btn.setText("Resume")
            self.tests_view.status_label.setText("Saved speed test restored (paused). Click Resume to continue.")

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self._save_paused_sessions()
        finally:
            self.db.close()
        super().closeEvent(event)
