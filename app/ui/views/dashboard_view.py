"""Dashboard view featuring a hero banner, daily goal, accented KPIs, charts, and heatmap."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.data.db import Database
from app.ui.styles import ThemePalette
from app.ui.widgets.charts import LineChartWidget
from app.ui.widgets.virtual_keyboard import VirtualKeyboardWidget


class _KpiCard(QFrame):
    """Elevated KPI card with a colored accent top strip."""

    def __init__(
        self, label: str, value: str = "0", accent_hex: str = "#6366F1", parent: QWidget | None = None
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

        lay = QVBoxLayout()
        lay.setContentsMargins(16, 12, 16, 13)
        lay.setSpacing(4)
        self.lbl = QLabel(label)
        self.lbl.setObjectName("MetricLabel")
        self.val = QLabel(value)
        self.val.setObjectName("MetricValue")
        lay.addWidget(self.lbl)
        lay.addWidget(self.val)
        outer.addLayout(lay)

    def set_value(self, text: str) -> None:
        self.val.setText(text)


class DashboardView(QWidget):
    """Home overview with hero banner, progress charts, weak-key action, and daily goal."""

    fix_weak_keys_clicked = Signal()
    continue_learning_clicked = Signal()
    speed_test_clicked = Signal()
    switch_profile_clicked = Signal()

    def __init__(
        self, db: Database, palette: ThemePalette, layout_id: str = "qwerty", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.palette = palette
        self.layout_id = layout_id
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(26, 22, 26, 24)
        lay.setSpacing(16)

        # Hero Banner Card
        hero = QFrame()
        hero.setObjectName("HeroCard")
        hero_lay = QVBoxLayout(hero)
        hero_lay.setContentsMargins(22, 18, 22, 18)
        hero_lay.setSpacing(14)

        top_row = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(4)
        self.greeting_label = QLabel("Welcome back!")
        self.greeting_label.setObjectName("PageTitle")
        self.level_sub = QLabel("Level 1 • 0 XP • 0 day streak")
        self.level_sub.setObjectName("PillBadge")
        t_box.addWidget(self.greeting_label)
        t_box.addWidget(self.level_sub, alignment=Qt.AlignmentFlag.AlignLeft)
        top_row.addLayout(t_box)
        top_row.addStretch(1)

        self.switch_prof_btn = QPushButton("Switch Profile")
        self.switch_prof_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.switch_prof_btn.clicked.connect(self.switch_profile_clicked.emit)

        self.learn_btn = QPushButton("Continue Learning")
        self.learn_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.learn_btn.clicked.connect(self.continue_learning_clicked.emit)

        self.test_btn = QPushButton("Speed Test")
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self.speed_test_clicked.emit)

        self.fix_weak_btn = QPushButton("⚡ Fix My Weak Keys")
        self.fix_weak_btn.setObjectName("PrimaryButton")
        self.fix_weak_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fix_weak_btn.clicked.connect(self.fix_weak_keys_clicked.emit)

        top_row.addWidget(self.switch_prof_btn)
        top_row.addWidget(self.learn_btn)
        top_row.addWidget(self.test_btn)
        top_row.addWidget(self.fix_weak_btn)
        hero_lay.addLayout(top_row)

        # Integrated Daily Goal Bar inside Hero
        g_top = QHBoxLayout()
        self.goal_label = QLabel("Daily Goal: 0 / 15 min")
        self.goal_label.setObjectName("SectionTitle")
        self.goal_pct_label = QLabel("0%")
        self.goal_pct_label.setObjectName("MutedLabel")
        g_top.addWidget(self.goal_label)
        g_top.addStretch(1)
        g_top.addWidget(self.goal_pct_label)
        self.goal_bar = QProgressBar()
        self.goal_bar.setRange(0, 100)
        hero_lay.addLayout(g_top)
        hero_lay.addWidget(self.goal_bar)
        lay.addWidget(hero)

        # Accented KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_best_wpm = _KpiCard("Best WPM", "0", "#6366F1")
        self.kpi_avg_wpm = _KpiCard("Average WPM", "0", "#38BDF8")
        self.kpi_acc = _KpiCard("Avg Accuracy", "100%", "#34D399")
        self.kpi_streak = _KpiCard("Daily Streak", "0d", "#F59E0B")
        self.kpi_time = _KpiCard("Practice Time", "0m", "#A78BFA")
        self.kpi_lessons = _KpiCard("Lessons Passed", "0", "#F472B6")
        for card in (
            self.kpi_best_wpm,
            self.kpi_avg_wpm,
            self.kpi_acc,
            self.kpi_streak,
            self.kpi_time,
            self.kpi_lessons,
        ):
            kpi_row.addWidget(card, 1)
        lay.addLayout(kpi_row)

        # Charts row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)
        self.wpm_chart = LineChartWidget("Net WPM Trend", " WPM", y_min=0.0, palette=self.palette)
        self.acc_chart = LineChartWidget(
            "Accuracy Trend", "%", line_color="#34D399", y_min=50.0, y_max=100.0, palette=self.palette
        )
        charts_row.addWidget(self.wpm_chart, 1)
        charts_row.addWidget(self.acc_chart, 1)
        lay.addLayout(charts_row)

        # Heatmap card
        hm_hdr = QHBoxLayout()
        hm_title = QLabel("Keyboard Accuracy Heatmap")
        hm_title.setObjectName("SectionTitle")
        hm_sub = QLabel("Live mastery across every key based on your practice history")
        hm_sub.setObjectName("MutedLabel")
        hm_hdr.addWidget(hm_title)
        hm_hdr.addSpacing(10)
        hm_hdr.addWidget(hm_sub)
        hm_hdr.addStretch(1)
        lay.addLayout(hm_hdr)

        self.heatmap_kb = VirtualKeyboardWidget(self.layout_id, self.palette)
        self.heatmap_kb.set_heatmap_data({}, enabled=True)
        lay.addWidget(self.heatmap_kb)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def apply_settings(self, palette: ThemePalette, layout_id: str) -> None:
        self.palette = palette
        self.layout_id = layout_id
        self.wpm_chart.set_palette(palette)
        self.acc_chart.set_palette(palette)
        self.heatmap_kb.set_palette(palette)
        self.heatmap_kb.set_layout(layout_id)

    def refresh(self, profile_id: int) -> None:
        """Reload all dashboard KPIs, charts, and heatmap from SQLite."""
        summary = self.db.get_profile_summary(profile_id)
        prof = summary["profile"]
        name = prof.get("name", "Typist")
        avatar = prof.get("avatar", "⌨️")
        level = int(prof.get("level", 1))
        xp = int(prof.get("xp", 0))
        streak = int(prof.get("streak_days", 0))
        goal_min = max(1, int(prof.get("daily_goal_minutes", 15)))

        self.greeting_label.setText(f"{avatar}  Welcome back, {name}")
        self.level_sub.setText(f"Level {level}  •  {xp} XP  •  🔥 {streak}-day streak")

        today_min = summary["today_seconds"] / 60.0
        pct = min(100, int((today_min / goal_min) * 100))
        self.goal_label.setText(f"Daily Goal: {today_min:.1f} / {goal_min} min")
        self.goal_pct_label.setText(f"{pct}% complete")
        self.goal_bar.setValue(pct)

        self.kpi_best_wpm.set_value(f"{summary['best_wpm']:.0f}")
        self.kpi_avg_wpm.set_value(f"{summary['avg_wpm']:.0f}")
        self.kpi_acc.set_value(f"{summary['avg_accuracy']:.1f}%")
        self.kpi_streak.set_value(f"{streak}d")
        total_mins = int(summary["total_seconds"] // 60)
        hours, mins = divmod(total_mins, 60)
        self.kpi_time.set_value(f"{hours}h {mins}m" if hours else f"{mins}m")
        self.kpi_lessons.set_value(str(summary["lessons_completed"]))

        history = list(reversed(self.db.get_test_history(profile_id, limit=25)))
        self.wpm_chart.set_series([float(r["net_wpm"]) for r in history])
        self.acc_chart.set_series([float(r["accuracy"]) for r in history])

        heatmap = self.db.get_key_accuracy_heatmap(profile_id)
        self.heatmap_kb.set_heatmap_data(heatmap, enabled=True)
