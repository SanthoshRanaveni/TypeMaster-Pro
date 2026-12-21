"""Typing Games View: Word Rain, Ghost Race, Key Target Sniper, and Badges Showcase."""

from __future__ import annotations

from dataclasses import dataclass
import random
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.adaptive import identify_weak_targets
from app.core.engine import TypingEngine
from app.core.gamification import BADGE_CATALOG
from app.data.db import Database
from app.data.word_lists import QUOTES_CORPUS, load_common_words
from app.ui.styles import ThemePalette, get_palette
from app.ui.widgets.typing_widget import TypingCanvasWidget


# ---------------- GAME 1: WORD RAIN ----------------
@dataclass
class _FallingWord:
    word: str
    x: float
    y: float
    speed: float


class WordRainCanvas(QWidget):
    """Arcade falling-words canvas."""

    score_changed = Signal(int, int, int)  # (score, lives, combo)
    game_over = Signal(int)

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(340)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.words_pool = [w for w in load_common_words() if 3 <= len(w) <= 8] or ["type", "fast", "focus"]
        self.active_words: list[_FallingWord] = []
        self.typed_buffer = ""
        self.score = 0
        self.lives = 5
        self.combo = 0
        self.running = False
        self.difficulty = "medium"
        self._last_spawn = 0.0
        self._last_frame = 0.0

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(33)
        self._tick_timer.timeout.connect(self._step)

    def start_game(self, difficulty: str) -> None:
        self.difficulty = difficulty.lower()
        self.active_words.clear()
        self.typed_buffer = ""
        self.score = 0
        self.lives = 5
        self.combo = 0
        self.running = True
        now = time.perf_counter()
        self._last_spawn = now - 2.0
        self._last_frame = now
        self._tick_timer.start()
        self.score_changed.emit(self.score, self.lives, self.combo)
        self.setFocus()
        self.update()

    def stop_game(self) -> None:
        self.running = False
        self._tick_timer.stop()
        self.update()

    def _difficulty_params(self) -> tuple[float, float]:
        if self.difficulty == "easy":
            return 38.0, 2.2
        if self.difficulty == "hard":
            return 85.0, 1.15
        return 58.0, 1.6

    def _step(self) -> None:
        if not self.running:
            return
        now = time.perf_counter()
        dt = min(0.1, max(0.005, now - self._last_frame))
        self._last_frame = now

        base_speed, spawn_interval = self._difficulty_params()
        # Gently accelerate as score climbs
        speed_mult = 1.0 + min(1.0, self.score / 800.0)
        if now - self._last_spawn >= max(0.65, spawn_interval / speed_mult):
            self._spawn_word(base_speed * speed_mult)
            self._last_spawn = now

        bottom_limit = max(240.0, float(self.height()) - 42.0)
        survivors: list[_FallingWord] = []
        for fw in self.active_words:
            fw.y += fw.speed * dt
            if fw.y >= bottom_limit:
                self.lives -= 1
                self.combo = 0
                if self.typed_buffer and fw.word.startswith(self.typed_buffer):
                    self.typed_buffer = ""
            else:
                survivors.append(fw)
        self.active_words = survivors
        self.score_changed.emit(self.score, max(0, self.lives), self.combo)

        if self.lives <= 0:
            self.running = False
            self._tick_timer.stop()
            self.game_over.emit(self.score)
        self.update()

    def _spawn_word(self, speed: float) -> None:
        w = random.choice(self.words_pool)
        max_x = max(140.0, float(self.width()) - 140.0)
        x = random.uniform(24.0, max_x)
        self.active_words.append(_FallingWord(w, x, 24.0, speed * random.uniform(0.85, 1.15)))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if not self.running:
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Backspace:
            self.typed_buffer = self.typed_buffer[:-1]
            self.update()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.typed_buffer = ""
            self.update()
            return
        ch = event.text().lower()
        if not ch or not ch.isalpha():
            return

        candidate = self.typed_buffer + ch
        matches = [fw for fw in self.active_words if fw.word.startswith(candidate)]
        if matches:
            self.typed_buffer = candidate
            exact = [fw for fw in matches if fw.word == candidate]
            if exact:
                target = max(exact, key=lambda f: f.y)
                self.active_words.remove(target)
                self.combo += 1
                self.score += len(target.word) * 10 + min(50, self.combo * 2)
                self.typed_buffer = ""
                self.score_changed.emit(self.score, self.lives, self.combo)
        else:
            # Also check if single character starts a new word when buffer misses
            fresh = [fw for fw in self.active_words if fw.word.startswith(ch)]
            if fresh and not self.typed_buffer:
                self.typed_buffer = ch
            else:
                self.combo = 0
                self.score_changed.emit(self.score, self.lives, self.combo)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = self.palette
        rect = self.rect()
        painter.setPen(QPen(QColor(p.border), 1.0))
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(1, 1, rect.width() - 2, rect.height() - 2), 12, 12)

        # Danger line
        floor_y = rect.height() - 38
        painter.setPen(QPen(QColor(p.error_fg), 1.5, Qt.PenStyle.DashLine))
        painter.drawLine(14, floor_y, rect.width() - 14, floor_y)

        if not self.running and self.lives <= 0:
            painter.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
            painter.setPen(QColor(p.error_fg))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"Game Over! Final Score: {self.score}")
            return
        if not self.running:
            painter.setFont(QFont("Segoe UI", 14, QFont.Weight.DemiBold))
            painter.setPen(QColor(p.text_muted))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Click 'Start Word Rain' and type falling words!")
            return

        font = QFont("Consolas", 15, QFont.Weight.Bold)
        painter.setFont(font)
        fm = painter.fontMetrics()

        for fw in self.active_words:
            matched = bool(self.typed_buffer) and fw.word.startswith(self.typed_buffer)
            prefix_len = len(self.typed_buffer) if matched else 0
            text_w = fm.horizontalAdvance(fw.word) + 18
            box = QRectF(fw.x, fw.y, text_w, 30)
            painter.setPen(QPen(QColor(p.accent if matched else p.border), 1.5))
            painter.setBrush(QColor(p.bg_surface))
            painter.drawRoundedRect(box, 8, 8)

            tx = fw.x + 9
            if prefix_len > 0:
                pref = fw.word[:prefix_len]
                rest = fw.word[prefix_len:]
                painter.setPen(QColor(p.correct_fg))
                painter.drawText(QRectF(tx, fw.y, text_w, 30), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, pref)
                tx += fm.horizontalAdvance(pref)
                painter.setPen(QColor(p.text_primary))
                painter.drawText(QRectF(tx, fw.y, text_w, 30), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, rest)
            else:
                painter.setPen(QColor(p.text_primary))
                painter.drawText(box, Qt.AlignmentFlag.AlignCenter, fw.word)

        # Typed buffer bar at bottom
        painter.setFont(QFont("Consolas", 13, QFont.Weight.Bold))
        painter.setPen(QColor(p.accent))
        painter.drawText(
            QRectF(16, floor_y + 4, rect.width() - 32, 30),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"Typing: {self.typed_buffer}_",
        )


# ---------------- GAME 2: GHOST RACE ----------------
class _RaceTrackWidget(QWidget):
    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.player_prog = 0.0
        self.ghost_prog = 0.0
        self.ghost_wpm = 40.0
        self.setMinimumHeight(96)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = self.palette
        w = float(self.width())
        h = float(self.height())

        painter.setPen(QPen(QColor(p.border), 1.0))
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)

        track_x = 120.0
        track_w = max(100.0, w - track_x - 36.0)
        lanes = [
            ("You", self.player_prog, QColor(p.correct_fg), 26.0),
            (f"Ghost ({self.ghost_wpm:.0f})", self.ghost_prog, QColor(p.warning), 64.0),
        ]
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        for label, prog, col, cy in lanes:
            painter.setPen(QColor(p.text_secondary))
            painter.drawText(QRectF(14, cy - 12, 100, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
            painter.setPen(QPen(QColor(p.border), 1.0))
            painter.setBrush(QColor(p.bg_surface))
            painter.drawRoundedRect(QRectF(track_x, cy - 6, track_w, 12), 6, 6)
            fill_w = max(0.0, min(1.0, prog)) * track_w
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(col)
            painter.drawRoundedRect(QRectF(track_x, cy - 6, fill_w, 12), 6, 6)
            painter.drawEllipse(QRectF(track_x + fill_w - 8, cy - 8, 16, 16))


# ---------------- GAME 3: KEY TARGET SNIPER ----------------
class KeyTargetCanvas(QWidget):
    """Focuses on selected keys with timed target rings."""

    score_changed = Signal(int, int, float)  # (score, hits, accuracy)
    game_over = Signal(int)

    def __init__(self, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.target_keys: list[str] = list("asdfjkl;")
        self.current_target: str = "f"
        self.target_pos: tuple[float, float] = (0.5, 0.5)
        self.score = 0
        self.hits = 0
        self.attempts = 0
        self.time_left = 30.0
        self.running = False
        self._last_tick = 0.0

        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)

    def start(self, keys: list[str], difficulty: str) -> None:
        clean = [k for k in keys if k and k != " "]
        self.target_keys = clean or list("asdfjkl;")
        self.score = 0
        self.hits = 0
        self.attempts = 0
        self.time_left = 40.0 if difficulty.lower() == "easy" else (30.0 if difficulty.lower() == "medium" else 25.0)
        self.running = True
        self._last_tick = time.perf_counter()
        self._spawn_next()
        self._timer.start()
        self.setFocus()
        self.score_changed.emit(0, 0, 100.0)
        self.update()

    def stop(self) -> None:
        self.running = False
        self._timer.stop()
        self.update()

    def _spawn_next(self) -> None:
        self.current_target = random.choice(self.target_keys)
        self.target_pos = (random.uniform(0.15, 0.85), random.uniform(0.22, 0.78))

    def _tick(self) -> None:
        if not self.running:
            return
        now = time.perf_counter()
        dt = now - self._last_tick
        self._last_tick = now
        self.time_left = max(0.0, self.time_left - dt)
        if self.time_left <= 0.0:
            self.running = False
            self._timer.stop()
            self.game_over.emit(self.score)
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if not self.running:
            event.ignore()
            return
        ch = event.text()
        if not ch:
            return
        self.attempts += 1
        if ch == self.current_target:
            self.hits += 1
            self.score += 15
            self._spawn_next()
        else:
            self.score = max(0, self.score - 5)
        acc = (self.hits / self.attempts * 100.0) if self.attempts else 100.0
        self.score_changed.emit(self.score, self.hits, acc)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p = self.palette
        rect = self.rect()
        painter.setPen(QPen(QColor(p.border), 1.0))
        painter.setBrush(QColor(p.bg_card))
        painter.drawRoundedRect(QRectF(1, 1, rect.width() - 2, rect.height() - 2), 12, 12)

        if not self.running:
            msg = f"Target Practice Complete! Score: {self.score}" if self.attempts > 0 else "Select target keys and click 'Start Target Game'"
            painter.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
            painter.setPen(QColor(p.text_secondary))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, msg)
            return

        # Timer header
        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.setPen(QColor(p.text_secondary))
        painter.drawText(QRectF(16, 10, rect.width() - 32, 24), Qt.AlignmentFlag.AlignRight, f"Time Left: {self.time_left:.1f}s")

        cx = rect.width() * self.target_pos[0]
        cy = rect.height() * self.target_pos[1]
        r = 38.0
        painter.setPen(QPen(QColor(p.caret), 3.0))
        painter.setBrush(QColor(p.accent))
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Consolas", 24, QFont.Weight.Bold))
        painter.drawText(QRectF(cx - r, cy - r, r * 2, r * 2), Qt.AlignmentFlag.AlignCenter, self.current_target)


# ---------------- GAMES & BADGES VIEW ----------------
class GamesView(QWidget):
    """Houses 3 typing games with high scores and the Gamification Badges tab."""

    game_score_recorded = Signal(str, int, float, float)  # (game_mode, score, net_wpm, accuracy)

    def __init__(self, db: Database, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.palette = palette
        self.active_profile_id = 1
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("Typing Arcade & Achievements")
        title.setObjectName("PageTitle")
        sub = QLabel("Sharpen speed, reflexes, and problem keys through 3 offline mini-games and unlockable badges.")
        sub.setObjectName("MutedLabel")
        root.addWidget(title)
        root.addWidget(sub)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self._build_word_rain_tab()
        self._build_ghost_race_tab()
        self._build_key_target_tab()
        self._build_badges_tab()

    def _build_word_rain_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(QLabel("Difficulty:"))
        self.wr_diff = QComboBox()
        self.wr_diff.addItems(["Easy", "Medium", "Hard"])
        self.wr_diff.setCurrentIndex(1)
        top.addWidget(self.wr_diff)

        self.wr_stats = QLabel("Score: 0  |  Lives: 5  |  Combo: 0")
        self.wr_stats.setObjectName("SectionTitle")
        top.addSpacing(16)
        top.addWidget(self.wr_stats)
        top.addStretch(1)

        self.wr_best = QLabel("Best: 0")
        self.wr_best.setObjectName("MutedLabel")
        top.addWidget(self.wr_best)

        start_btn = QPushButton("Start Word Rain")
        start_btn.setObjectName("PrimaryButton")
        start_btn.clicked.connect(lambda: self.wr_canvas.start_game(self.wr_diff.currentText()))
        top.addWidget(start_btn)
        lay.addLayout(top)

        self.wr_canvas = WordRainCanvas(self.palette)
        self.wr_canvas.score_changed.connect(
            lambda sc, lv, cb: self.wr_stats.setText(f"Score: {sc}  |  Lives: {lv}  |  Combo: {cb}")
        )
        self.wr_canvas.game_over.connect(self._on_word_rain_over)
        lay.addWidget(self.wr_canvas, 1)
        self.tabs.addTab(w, "Word Rain")

    def _build_ghost_race_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(QLabel("Ghost Difficulty:"))
        self.gr_diff = QComboBox()
        self.gr_diff.addItems(["Personal Best / 35 WPM", "Medium (50 WPM)", "Hard (75 WPM)"])
        top.addWidget(self.gr_diff)

        self.gr_status = QLabel("Start typing to race the ghost!")
        self.gr_status.setObjectName("SectionTitle")
        top.addSpacing(14)
        top.addWidget(self.gr_status)
        top.addStretch(1)

        new_race_btn = QPushButton("New Race")
        new_race_btn.setObjectName("PrimaryButton")
        new_race_btn.clicked.connect(self._reset_ghost_race)
        top.addWidget(new_race_btn)
        lay.addLayout(top)

        self.gr_track = _RaceTrackWidget(self.palette)
        lay.addWidget(self.gr_track)

        self.gr_engine = TypingEngine(random.choice(QUOTES_CORPUS))
        self.gr_canvas = TypingCanvasWidget(self.gr_engine, self.palette)
        self.gr_canvas.keystroke_processed.connect(lambda _r: self._update_ghost_race())
        self.gr_canvas.session_completed.connect(self._finish_ghost_race)
        lay.addWidget(self.gr_canvas, 1)

        self._gr_timer = QTimer(self)
        self._gr_timer.setInterval(80)
        self._gr_timer.timeout.connect(self._update_ghost_race)
        self._gr_timer.start()

        self.tabs.addTab(w, "Ghost Race")

    def _build_key_target_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(QLabel("Focus Keys:"))
        self.kt_preset = QComboBox()
        self.kt_preset.addItem("Weakest Keys (Auto)", "weak")
        self.kt_preset.addItem("Home Row (a-l;)", "asdfghjkl;")
        self.kt_preset.addItem("Top Row (q-p)", "qwertyuiop")
        self.kt_preset.addItem("Bottom Row (z-/)", "zxcvbnm,./")
        self.kt_preset.addItem("Numbers (0-9)", "0123456789")
        self.kt_preset.addItem("Custom", "custom")
        top.addWidget(self.kt_preset)

        self.kt_custom = QLineEdit("qazwsx")
        self.kt_custom.setFixedWidth(120)
        self.kt_custom.setPlaceholderText("Custom keys")
        top.addWidget(self.kt_custom)

        self.kt_diff = QComboBox()
        self.kt_diff.addItems(["Easy", "Medium", "Hard"])
        self.kt_diff.setCurrentIndex(1)
        top.addWidget(self.kt_diff)

        self.kt_stats = QLabel("Score: 0  |  Hits: 0  |  Acc: 100%")
        self.kt_stats.setObjectName("SectionTitle")
        top.addSpacing(10)
        top.addWidget(self.kt_stats)
        top.addStretch(1)

        start_btn = QPushButton("Start Target Game")
        start_btn.setObjectName("PrimaryButton")
        start_btn.clicked.connect(self._start_key_target)
        top.addWidget(start_btn)
        lay.addLayout(top)

        self.kt_canvas = KeyTargetCanvas(self.palette)
        self.kt_canvas.score_changed.connect(
            lambda sc, hits, acc: self.kt_stats.setText(f"Score: {sc}  |  Hits: {hits}  |  Acc: {acc:.0f}%")
        )
        self.kt_canvas.game_over.connect(self._on_key_target_over)
        lay.addWidget(self.kt_canvas, 1)
        self.tabs.addTab(w, "Key Sniper")

    def _build_badges_tab(self) -> None:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(16, 16, 16, 16)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        self.badges_grid = QGridLayout(host)
        self.badges_grid.setSpacing(12)
        scroll.setWidget(host)
        outer.addWidget(scroll)
        self.tabs.addTab(w, "Badges & Achievements")

    def apply_settings(self, palette: ThemePalette, font_size: int, dyslexia_font: bool) -> None:
        self.palette = palette
        self.wr_canvas.palette = palette
        self.gr_track.palette = palette
        self.kt_canvas.palette = palette
        self.gr_canvas.set_palette(palette)
        self.gr_canvas.set_typing_font(font_size, dyslexia_font)

    def refresh(self, profile_id: int) -> None:
        self.active_profile_id = profile_id
        wr_hist = self.db.get_test_history(profile_id, limit=30, mode="game_word_rain")
        best_wr = max((int(r["gross_wpm"]) for r in wr_hist), default=0)
        self.wr_best.setText(f"Best: {best_wr}")
        self._reset_ghost_race()
        self._refresh_badges(profile_id)

    def _refresh_badges(self, profile_id: int) -> None:
        while self.badges_grid.count():
            item = self.badges_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        unlocked = {a["badge_id"]: a["unlocked_at"] for a in self.db.list_achievements(profile_id)}
        for idx, badge in enumerate(BADGE_CATALOG):
            card = QFrame()
            card.setObjectName("Card" if badge.badge_id in unlocked else "SurfaceCard")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
            c_lay.setSpacing(4)
            is_on = badge.badge_id in unlocked
            head = QLabel(f"{badge.icon if is_on else '🔒'}  {badge.title}")
            head.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {'#34D399' if is_on else '#6E7D91'};")
            desc = QLabel(badge.description)
            desc.setWordWrap(True)
            desc.setObjectName("MutedLabel")
            status = QLabel(f"Unlocked: {unlocked[badge.badge_id][:10]}" if is_on else "Locked")
            status.setObjectName("MutedLabel")
            c_lay.addWidget(head)
            c_lay.addWidget(desc)
            c_lay.addWidget(status)
            self.badges_grid.addWidget(card, idx // 2, idx % 2)

    def _on_word_rain_over(self, score: int) -> None:
        self.game_score_recorded.emit("game_word_rain", score, float(score), 100.0)
        self._refresh_badges(self.active_profile_id)

    def _reset_ghost_race(self) -> None:
        idx = self.gr_diff.currentIndex()
        if idx == 0:
            summary = self.db.get_profile_summary(self.active_profile_id)
            ghost_wpm = max(35.0, float(summary.get("best_wpm", 0.0)))
        elif idx == 1:
            ghost_wpm = 50.0
        else:
            ghost_wpm = 75.0
        self.gr_track.ghost_wpm = ghost_wpm
        self.gr_track.player_prog = 0.0
        self.gr_track.ghost_prog = 0.0
        passage = random.choice(QUOTES_CORPUS) + " " + random.choice(QUOTES_CORPUS)
        self.gr_engine.reset(passage)
        self.gr_canvas.refresh_text()
        self.gr_status.setText(f"Racing Ghost at {ghost_wpm:.0f} WPM — Type to start!")
        self.gr_track.update()

    def _update_ghost_race(self) -> None:
        if not self.gr_engine.started or self.gr_engine.finished:
            return
        total_chars = max(1, len(self.gr_engine.target_text))
        self.gr_track.player_prog = self.gr_engine.cursor / total_chars
        # Ghost moves at ghost_wpm * 5 chars/min
        ghost_cps = (self.gr_track.ghost_wpm * 5.0) / 60.0
        self.gr_track.ghost_prog = min(1.0, (self.gr_engine.elapsed_seconds() * ghost_cps) / total_chars)
        snap = self.gr_engine.get_metrics()
        diff = snap.net_wpm - self.gr_track.ghost_wpm
        lead = f"+{diff:.1f}" if diff >= 0 else f"{diff:.1f}"
        self.gr_status.setText(f"Your Pace: {snap.net_wpm:.1f} WPM ({lead} vs Ghost)")
        self.gr_track.update()

    def _finish_ghost_race(self) -> None:
        snap = self.gr_engine.get_metrics(live_smoothing=False)
        won = self.gr_track.ghost_prog < 1.0 or snap.net_wpm >= self.gr_track.ghost_wpm
        self.gr_track.player_prog = 1.0
        self.gr_track.update()
        self.gr_status.setText(
            f"{'You beat the Ghost!' if won else 'Ghost finished first!'} Net {snap.net_wpm:.1f} WPM ({snap.accuracy:.1f}%)"
        )
        score = int(snap.net_wpm * 5 + (100 if won else 20))
        self.game_score_recorded.emit("game_ghost_race", score, snap.net_wpm, snap.accuracy)
        self._refresh_badges(self.active_profile_id)

    def _start_key_target(self) -> None:
        preset = str(self.kt_preset.currentData() or "weak")
        if preset == "weak":
            weak, _ = identify_weak_targets(self.db, self.active_profile_id, top_keys=6)
            keys = weak
        elif preset == "custom":
            keys = list(self.kt_custom.text().strip()) or list("asdf")
        else:
            keys = list(preset)
        self.kt_canvas.start(keys, self.kt_diff.currentText())

    def _on_key_target_over(self, score: int) -> None:
        acc = (self.kt_canvas.hits / self.kt_canvas.attempts * 100.0) if self.kt_canvas.attempts else 100.0
        self.game_score_recorded.emit("game_key_sniper", score, float(score), acc)
        self._refresh_badges(self.active_profile_id)
