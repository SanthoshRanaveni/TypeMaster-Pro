"""Detailed analytics view: charts, key/bigram stats, history, and local leaderboard."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.data.db import Database
from app.ui.styles import ThemePalette
from app.ui.widgets.charts import LineChartWidget
from app.ui.widgets.virtual_keyboard import VirtualKeyboardWidget


class StatsView(QWidget):
    """Analytics, key/bigram breakdown, session history, and local leaderboard."""

    def __init__(
        self, db: Database, palette: ThemePalette, layout_id: str = "qwerty", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.palette = palette
        self.layout_id = layout_id
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        title = QLabel("Statistics & Analytics")
        title.setObjectName("PageTitle")
        sub = QLabel("Deep dive into WPM trends, weak keys, mistyped pairs, bigrams, and local profile rankings.")
        sub.setObjectName("MutedLabel")
        root.addWidget(title)
        root.addWidget(sub)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # Tab 1: Charts + Heatmap
        t1 = QWidget()
        t1_lay = QVBoxLayout(t1)
        t1_lay.setContentsMargins(16, 16, 16, 16)
        t1_lay.setSpacing(12)
        c_row = QHBoxLayout()
        self.wpm_chart = LineChartWidget("Net WPM Over Time", " WPM", y_min=0.0, palette=self.palette)
        self.acc_chart = LineChartWidget(
            "Accuracy Over Time", "%", line_color="#34D399", y_min=50.0, y_max=100.0, palette=self.palette
        )
        c_row.addWidget(self.wpm_chart, 1)
        c_row.addWidget(self.acc_chart, 1)
        t1_lay.addLayout(c_row)

        self.heatmap_kb = VirtualKeyboardWidget(self.layout_id, self.palette)
        self.heatmap_kb.set_heatmap_data({}, enabled=True)
        t1_lay.addWidget(self.heatmap_kb)
        tabs.addTab(t1, "Trends & Heatmap")

        # Tab 2: Per-Key & Bigram Stats
        t2 = QWidget()
        t2_lay = QHBoxLayout(t2)
        t2_lay.setContentsMargins(16, 16, 16, 16)
        t2_lay.setSpacing(14)

        left_box = QVBoxLayout()
        left_lbl = QLabel("Per-Key Accuracy & Common Confusions")
        left_lbl.setObjectName("SectionTitle")
        self.key_table = QTableWidget(0, 5)
        self.key_table.setHorizontalHeaderLabels(["Key", "Attempts", "Accuracy", "Avg ms", "Often Mistyped As"])
        self.key_table.horizontalHeader().setStretchLastSection(True)
        left_box.addWidget(left_lbl)
        left_box.addWidget(self.key_table)

        right_box = QVBoxLayout()
        right_lbl = QLabel("Slowest Key Transitions (Bigrams)")
        right_lbl.setObjectName("SectionTitle")
        self.bigram_table = QTableWidget(0, 4)
        self.bigram_table.setHorizontalHeaderLabels(["Bigram", "Attempts", "Errors", "Avg Latency (ms)"])
        self.bigram_table.horizontalHeader().setStretchLastSection(True)
        right_box.addWidget(right_lbl)
        right_box.addWidget(self.bigram_table)

        t2_lay.addLayout(left_box, 3)
        t2_lay.addLayout(right_box, 2)
        tabs.addTab(t2, "Keys & Bigrams")

        # Tab 3: Session History
        t3 = QWidget()
        t3_lay = QVBoxLayout(t3)
        t3_lay.setContentsMargins(16, 16, 16, 16)
        self.history_table = QTableWidget(0, 7)
        self.history_table.setHorizontalHeaderLabels(
            ["Date", "Mode", "Net WPM", "Gross WPM", "Accuracy", "Errors", "Duration"]
        )
        self.history_table.horizontalHeader().setStretchLastSection(True)
        t3_lay.addWidget(self.history_table)
        tabs.addTab(t3, "Session History")

        # Tab 4: Local Leaderboard
        t4 = QWidget()
        t4_lay = QVBoxLayout(t4)
        t4_lay.setContentsMargins(16, 16, 16, 16)
        lb_note = QLabel("Local PC Leaderboard across all offline profiles:")
        lb_note.setObjectName("MutedLabel")
        self.leader_table = QTableWidget(0, 6)
        self.leader_table.setHorizontalHeaderLabels(
            ["Rank", "Profile", "Best WPM", "Avg Accuracy", "Level / XP", "Streak"]
        )
        self.leader_table.horizontalHeader().setStretchLastSection(True)
        t4_lay.addWidget(lb_note)
        t4_lay.addWidget(self.leader_table)
        tabs.addTab(t4, "Local Leaderboard")

    def apply_settings(self, palette: ThemePalette, layout_id: str) -> None:
        self.palette = palette
        self.layout_id = layout_id
        self.wpm_chart.set_palette(palette)
        self.acc_chart.set_palette(palette)
        self.heatmap_kb.set_palette(palette)
        self.heatmap_kb.set_layout(layout_id)

    def refresh(self, profile_id: int) -> None:
        history = self.db.get_test_history(profile_id, limit=50)
        ordered = list(reversed(history))
        self.wpm_chart.set_series([float(r["net_wpm"]) for r in ordered])
        self.acc_chart.set_series([float(r["accuracy"]) for r in ordered])
        self.heatmap_kb.set_heatmap_data(self.db.get_key_accuracy_heatmap(profile_id), enabled=True)

        # Key table sorted by lowest accuracy first
        keys = sorted(self.db.get_key_stats_list(profile_id), key=lambda k: (k["accuracy"], -k["attempts"]))
        self.key_table.setRowCount(len(keys))
        for r_idx, k in enumerate(keys):
            ch = "Space" if k["key_char"] == " " else ("Enter" if k["key_char"] == "\n" else k["key_char"])
            mistyped_str = ", ".join(
                f"'{('Space' if m[0] == ' ' else m[0])}' ({m[1]}x)" for m in k["mistyped"]
            ) or "—"
            vals = [
                ch,
                str(k["attempts"]),
                f"{k['accuracy']:.1f}%",
                f"{k['avg_latency_ms']:.0f}",
                mistyped_str,
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.key_table.setItem(r_idx, c_idx, item)

        # Bigrams table
        bigrams = self.db.get_slowest_bigrams(profile_id, limit=25)
        self.bigram_table.setRowCount(len(bigrams))
        for r_idx, b in enumerate(bigrams):
            vals = [
                b["bigram"].replace(" ", "␣"),
                str(b["attempts"]),
                str(b["errors"]),
                f"{b['avg_lat']:.0f}",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.bigram_table.setItem(r_idx, c_idx, item)

        # Session history
        self.history_table.setRowCount(len(history))
        for r_idx, row in enumerate(history):
            vals = [
                row["created_at"].replace("T", " "),
                row["mode"],
                f"{row['net_wpm']:.1f}",
                f"{row['gross_wpm']:.1f}",
                f"{row['accuracy']:.1f}%",
                str(row["error_count"]),
                f"{row['duration_seconds']:.0f}s",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.history_table.setItem(r_idx, c_idx, item)

        # Local leaderboard
        leaders = self.db.get_leaderboard()
        self.leader_table.setRowCount(len(leaders))
        for r_idx, lb in enumerate(leaders):
            vals = [
                f"#{r_idx + 1}",
                f"{lb['avatar']} {lb['name']}",
                f"{lb['best_wpm']:.1f} WPM",
                f"{lb['avg_acc']:.1f}%",
                f"Lv {lb['level']} ({lb['xp']} XP)",
                f"{lb['streak_days']}d",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.leader_table.setItem(r_idx, c_idx, item)
