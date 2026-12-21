"""First-run onboarding wizard and multi-profile switcher dialog."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.layouts import LAYOUTS
from app.data.db import Database
from app.ui.styles import ThemePalette
from app.ui.views.learn_view import PlacementTestDialog


AVATARS = ["⌨️", "🚀", "🦉", "⚡", "🦊", "🎯", "🏆", "🌟"]


class OnboardingDialog(QDialog):
    """First-run onboarding: profile setup, layout choice, and optional placement test."""

    def __init__(
        self, db: Database, palette: ThemePalette, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.palette = palette
        self.setWindowTitle("Welcome to TypeMaster Pro")
        self.resize(560, 430)

        self.selected_profile_id: int | None = None
        self.selected_layout_id: str = "qwerty"
        self.placement_wpm: float | None = None
        self.placement_acc: float | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)

        title = QLabel("Welcome to TypeMaster Pro")
        title.setObjectName("PageTitle")
        sub = QLabel("Set up your local profile and preferred keyboard layout. Everything stays 100% offline.")
        sub.setWordWrap(True)
        sub.setObjectName("MutedLabel")
        lay.addWidget(title)
        lay.addWidget(sub)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(10)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Your Name:"))
        self.name_edit = QLineEdit("Player 1")
        row1.addWidget(self.name_edit, 1)
        row1.addWidget(QLabel("Avatar:"))
        self.avatar_combo = QComboBox()
        self.avatar_combo.addItems(AVATARS)
        row1.addWidget(self.avatar_combo)
        c_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Keyboard Layout:"))
        self.layout_combo = QComboBox()
        for lid, spec in LAYOUTS.items():
            self.layout_combo.addItem(spec.name, lid)
        row2.addWidget(self.layout_combo, 1)

        row2.addWidget(QLabel("Daily Goal (min):"))
        self.goal_spin = QSpinBox()
        self.goal_spin.setRange(5, 120)
        self.goal_spin.setValue(15)
        row2.addWidget(self.goal_spin)
        c_lay.addLayout(row2)
        lay.addWidget(card)

        place_row = QHBoxLayout()
        self.placement_status = QLabel("Optional: Take a 1-minute placement test to unlock your skill level.")
        self.placement_status.setWordWrap(True)
        self.placement_status.setObjectName("MutedLabel")
        self.placement_btn = QPushButton("Take 1-Min Placement Test")
        self.placement_btn.clicked.connect(self._run_placement)
        place_row.addWidget(self.placement_status, 1)
        place_row.addWidget(self.placement_btn)
        lay.addLayout(place_row)

        lay.addStretch(1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        start_btn = QPushButton("Start Typing →")
        start_btn.setObjectName("PrimaryButton")
        start_btn.clicked.connect(self._finish)
        btns.addWidget(start_btn)
        lay.addLayout(btns)

    def _run_placement(self) -> None:
        lid = str(self.layout_combo.currentData() or "qwerty")
        dlg = PlacementTestDialog(self.palette, lid, self)
        if dlg.exec() and dlg.completed:
            self.placement_wpm = dlg.net_wpm_result
            self.placement_acc = dlg.accuracy_result
            self.placement_status.setText(
                f"Placement result: {self.placement_wpm:.1f} WPM at {self.placement_acc:.1f}% accuracy!"
            )

    def _finish(self) -> None:
        name = self.name_edit.text().strip() or "Player 1"
        avatar = self.avatar_combo.currentText()
        goal = self.goal_spin.value()
        prof = self.db.create_profile(name=name, avatar=avatar, daily_goal_minutes=goal)
        self.selected_profile_id = int(prof["id"])
        self.selected_layout_id = str(self.layout_combo.currentData() or "qwerty")
        self.db.set_global_setting("active_profile_id", self.selected_profile_id)
        self.db.set_global_setting("onboarding_done", True)
        self.db.save_setting("layout_id", self.selected_layout_id, profile_id=0)
        self.accept()


class ProfileManagerDialog(QDialog):
    """Create, switch, or delete local user profiles."""

    def __init__(self, db: Database, active_profile_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.selected_profile_id = active_profile_id
        self.setWindowTitle("User Profiles")
        self.resize(520, 400)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        title = QLabel("Manage Local Profiles")
        title.setObjectName("SectionTitle")
        lay.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(lambda _it: self._switch_selected())
        lay.addWidget(self.list_widget, 1)

        add_row = QHBoxLayout()
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("New profile name...")
        self.new_avatar = QComboBox()
        self.new_avatar.addItems(AVATARS)
        add_btn = QPushButton("Create Profile")
        add_btn.clicked.connect(self._create_profile)
        add_row.addWidget(self.new_name, 1)
        add_row.addWidget(self.new_avatar)
        add_row.addWidget(add_btn)
        lay.addLayout(add_row)

        btns = QHBoxLayout()
        del_btn = QPushButton("Delete Selected")
        del_btn.clicked.connect(self._delete_selected)
        btns.addWidget(del_btn)
        btns.addStretch(1)
        close_btn = QPushButton("Cancel")
        close_btn.clicked.connect(self.reject)
        switch_btn = QPushButton("Switch to Selected")
        switch_btn.setObjectName("PrimaryButton")
        switch_btn.clicked.connect(self._switch_selected)
        btns.addWidget(close_btn)
        btns.addWidget(switch_btn)
        lay.addLayout(btns)

        self._reload()

    def _reload(self) -> None:
        self.list_widget.clear()
        for p in self.db.list_profiles():
            item = QListWidgetItem(
                f"{p['avatar']}  {p['name']}   (Level {p['level']} • {p['xp']} XP • {p['streak_days']}d streak)"
            )
            item.setData(Qt.ItemDataRole.UserRole, int(p["id"]))
            self.list_widget.addItem(item)
            if int(p["id"]) == self.selected_profile_id:
                self.list_widget.setCurrentItem(item)

    def _create_profile(self) -> None:
        name = self.new_name.text().strip()
        if not name:
            return
        prof = self.db.create_profile(name, self.new_avatar.currentText(), 15)
        self.selected_profile_id = int(prof["id"])
        self.new_name.clear()
        self._reload()

    def _delete_selected(self) -> None:
        item = self.list_widget.currentItem()
        if not item:
            return
        pid = int(item.data(Qt.ItemDataRole.UserRole))
        profiles = self.db.list_profiles()
        if len(profiles) <= 1:
            QMessageBox.information(self, "Profiles", "At least one profile must remain.")
            return
        self.db.delete_profile(pid)
        remaining = self.db.list_profiles()
        self.selected_profile_id = int(remaining[0]["id"])
        self._reload()

    def _switch_selected(self) -> None:
        item = self.list_widget.currentItem()
        if not item:
            return
        self.selected_profile_id = int(item.data(Qt.ItemDataRole.UserRole))
        self.accept()
