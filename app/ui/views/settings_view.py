"""Settings View: themes, layouts, accessibility, sounds, ergonomics, and JSON/CSV export."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.layouts import LAYOUTS
from app.data.db import Database
from app.ui.views.onboarding_dialog import AVATARS


class PostureTipDialog(QDialog):
    """Ergonomics break reminder and posture checklist popup."""

    snooze_requested = Signal()

    def __init__(self, is_break: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Ergonomics & Break Reminder" if is_break else "Healthy Typing Posture")
        self.resize(480, 320)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)

        title = QLabel("Time for a Quick 20-Second Break!" if is_break else "Ergonomics & Posture Guide")
        title.setObjectName("PageTitle")
        lay.addWidget(title)

        tips = QLabel(
            "• Look 20 feet away for 20 seconds to relax your eyes (20-20-20 rule).\n"
            "• Drop your shoulders, shake out your fingers, and gently stretch your wrists.\n"
            "• Keep elbows near 90° and wrists floating above the desk edge.\n"
            "• Keep your monitor top near eye level so your neck stays neutral."
        )
        tips.setWordWrap(True)
        tips.setStyleSheet("font-size: 13px; line-height: 1.5;")
        lay.addWidget(tips)
        lay.addStretch(1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        if is_break:
            snooze = QPushButton("Remind in 5 min")
            snooze.clicked.connect(self._snooze)
            btns.addWidget(snooze)
        ok_btn = QPushButton("Back to Typing")
        ok_btn.setObjectName("PrimaryButton")
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(ok_btn)
        lay.addLayout(btns)

    def _snooze(self) -> None:
        self.snooze_requested.emit()
        self.accept()


class SettingsView(QWidget):
    """Full settings panel controlling appearance, layout, sound, ergonomics, and data export."""

    settings_changed = Signal(dict)
    profile_updated = Signal()
    profile_imported = Signal(int)
    manage_profiles_clicked = Signal()

    def __init__(self, db: Database, settings: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = dict(settings)
        self.active_profile_id = 1
        self._loading = False
        self._build_ui()
        self.load_settings(self.settings)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(14)

        title = QLabel("Settings & Preferences")
        title.setObjectName("PageTitle")
        sub = QLabel("Customize theme, keyboard layout, accessibility, sounds, ergonomics, and backups.")
        sub.setObjectName("MutedLabel")
        lay.addWidget(title)
        lay.addWidget(sub)

        # Card 1: Theme & Accessibility
        c1 = QFrame()
        c1.setObjectName("Card")
        c1_lay = QVBoxLayout(c1)
        c1_lay.setContentsMargins(18, 16, 18, 16)
        c1_lay.setSpacing(10)
        h1 = QLabel("Appearance & Accessibility")
        h1.setObjectName("SectionTitle")
        c1_lay.addWidget(h1)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark Mode", "dark")
        self.theme_combo.addItem("Light Mode", "light")
        self.theme_combo.currentIndexChanged.connect(self._emit_changed)
        r1.addWidget(self.theme_combo)

        r1.addSpacing(16)
        self.colorblind_chk = QCheckBox("Colorblind-Safe Palette")
        self.colorblind_chk.toggled.connect(self._emit_changed)
        r1.addWidget(self.colorblind_chk)
        r1.addStretch(1)
        c1_lay.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Typing Font Size:"))
        self.font_spin = QSpinBox()
        self.font_spin.setRange(14, 36)
        self.font_spin.setSuffix(" pt")
        self.font_spin.valueChanged.connect(self._emit_changed)
        r2.addWidget(self.font_spin)

        r2.addSpacing(16)
        self.dyslexia_chk = QCheckBox("Dyslexia-Friendly Font")
        self.dyslexia_chk.toggled.connect(self._emit_changed)
        r2.addWidget(self.dyslexia_chk)

        r2.addSpacing(16)
        self.hide_vk_chk = QCheckBox("Hide Virtual Keyboard (Advanced)")
        self.hide_vk_chk.toggled.connect(self._emit_changed)
        r2.addWidget(self.hide_vk_chk)
        r2.addStretch(1)
        c1_lay.addLayout(r2)
        lay.addWidget(c1)

        # Card 2: Keyboard Layout & Engine Behavior
        c2 = QFrame()
        c2.setObjectName("Card")
        c2_lay = QVBoxLayout(c2)
        c2_lay.setContentsMargins(18, 16, 18, 16)
        c2_lay.setSpacing(10)
        h2 = QLabel("Keyboard Layout & Typing Rules")
        h2.setObjectName("SectionTitle")
        c2_lay.addWidget(h2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel("Keyboard Layout:"))
        self.layout_combo = QComboBox()
        for lid, spec in LAYOUTS.items():
            self.layout_combo.addItem(spec.name, lid)
        self.layout_combo.currentIndexChanged.connect(self._emit_changed)
        r3.addWidget(self.layout_combo)

        r3.addSpacing(16)
        self.backspace_chk = QCheckBox("Allow Backspace")
        self.backspace_chk.toggled.connect(self._emit_changed)
        self.stop_err_chk = QCheckBox("Stop on Error (must type correct key)")
        self.stop_err_chk.toggled.connect(self._emit_changed)
        r3.addWidget(self.backspace_chk)
        r3.addWidget(self.stop_err_chk)
        r3.addStretch(1)
        c2_lay.addLayout(r3)
        lay.addWidget(c2)

        # Card 3: Audio & Ergonomics
        c3 = QFrame()
        c3.setObjectName("Card")
        c3_lay = QVBoxLayout(c3)
        c3_lay.setContentsMargins(18, 16, 18, 16)
        c3_lay.setSpacing(10)
        h3 = QLabel("Audio & Ergonomics")
        h3.setObjectName("SectionTitle")
        c3_lay.addWidget(h3)

        r4 = QHBoxLayout()
        self.sound_chk = QCheckBox("Keystroke Sounds")
        self.sound_chk.toggled.connect(self._emit_changed)
        r4.addWidget(self.sound_chk)
        r4.addSpacing(12)
        r4.addWidget(QLabel("Volume:"))
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setFixedWidth(180)
        self.vol_slider.valueChanged.connect(self._emit_changed)
        r4.addWidget(self.vol_slider)
        self.vol_lbl = QLabel("65%")
        r4.addWidget(self.vol_lbl)
        r4.addStretch(1)
        c3_lay.addLayout(r4)

        r5 = QHBoxLayout()
        r5.addWidget(QLabel("Break Reminder:"))
        self.break_combo = QComboBox()
        self.break_combo.addItem("Off", 0)
        self.break_combo.addItem("Every 15 minutes", 15)
        self.break_combo.addItem("Every 20 minutes", 20)
        self.break_combo.addItem("Every 30 minutes", 30)
        self.break_combo.addItem("Every 45 minutes", 45)
        self.break_combo.addItem("Every 60 minutes", 60)
        self.break_combo.currentIndexChanged.connect(self._emit_changed)
        r5.addWidget(self.break_combo)
        tip_btn = QPushButton("View Posture Tips")
        tip_btn.clicked.connect(lambda: PostureTipDialog(is_break=False, parent=self).exec())
        r5.addWidget(tip_btn)
        r5.addStretch(1)
        c3_lay.addLayout(r5)
        lay.addWidget(c3)

        # Card 4: Profile & Data Export/Import
        c4 = QFrame()
        c4.setObjectName("Card")
        c4_lay = QVBoxLayout(c4)
        c4_lay.setContentsMargins(18, 16, 18, 16)
        c4_lay.setSpacing(10)
        h4 = QLabel("Profile & Offline Data Backup")
        h4.setObjectName("SectionTitle")
        c4_lay.addWidget(h4)

        pr = QHBoxLayout()
        pr.addWidget(QLabel("Profile Name:"))
        self.prof_name_edit = QLineEdit()
        pr.addWidget(self.prof_name_edit, 1)
        pr.addWidget(QLabel("Avatar:"))
        self.prof_avatar_combo = QComboBox()
        self.prof_avatar_combo.addItems(AVATARS)
        pr.addWidget(self.prof_avatar_combo)
        pr.addWidget(QLabel("Daily Goal (min):"))
        self.prof_goal_spin = QSpinBox()
        self.prof_goal_spin.setRange(5, 180)
        pr.addWidget(self.prof_goal_spin)
        save_prof_btn = QPushButton("Save Profile")
        save_prof_btn.setObjectName("PrimaryButton")
        save_prof_btn.clicked.connect(self._save_profile_info)
        manage_btn = QPushButton("Switch / Manage")
        manage_btn.clicked.connect(self.manage_profiles_clicked.emit)
        pr.addWidget(save_prof_btn)
        pr.addWidget(manage_btn)
        c4_lay.addLayout(pr)

        dr = QHBoxLayout()
        exp_json = QPushButton("Export Progress (JSON)")
        exp_json.clicked.connect(self._export_json)
        imp_json = QPushButton("Import Progress (JSON)")
        imp_json.clicked.connect(self._import_json)
        exp_csv = QPushButton("Export Results (CSV)")
        exp_csv.clicked.connect(self._export_csv)
        dr.addWidget(exp_json)
        dr.addWidget(imp_json)
        dr.addWidget(exp_csv)
        dr.addStretch(1)
        c4_lay.addLayout(dr)
        lay.addWidget(c4)

        lay.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll)

    def load_settings(self, settings: dict) -> None:
        self._loading = True
        self.settings = dict(settings)
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(settings.get("theme", "dark"))))
        self.colorblind_chk.setChecked(bool(settings.get("colorblind", False)))
        self.font_spin.setValue(int(settings.get("font_size", 22)))
        self.dyslexia_chk.setChecked(bool(settings.get("dyslexia_font", False)))
        self.hide_vk_chk.setChecked(bool(settings.get("hide_virtual_keyboard", False)))
        self.layout_combo.setCurrentIndex(max(0, self.layout_combo.findData(settings.get("layout_id", "qwerty"))))
        self.backspace_chk.setChecked(bool(settings.get("allow_backspace", True)))
        self.stop_err_chk.setChecked(bool(settings.get("stop_on_error", False)))
        self.sound_chk.setChecked(bool(settings.get("sound_enabled", True)))
        vol = int(settings.get("sound_volume", 65))
        self.vol_slider.setValue(vol)
        self.vol_lbl.setText(f"{vol}%")
        self.break_combo.setCurrentIndex(
            max(0, self.break_combo.findData(int(settings.get("break_reminder_minutes", 20))))
        )
        self._loading = False

    def load_profile(self, profile_id: int) -> None:
        self.active_profile_id = profile_id
        prof = self.db.get_profile(profile_id)
        if prof:
            self.prof_name_edit.setText(str(prof["name"]))
            idx = self.prof_avatar_combo.findText(str(prof["avatar"]))
            if idx >= 0:
                self.prof_avatar_combo.setCurrentIndex(idx)
            self.prof_goal_spin.setValue(int(prof.get("daily_goal_minutes", 15)))

    def _emit_changed(self) -> None:
        if self._loading:
            return
        vol = self.vol_slider.value()
        self.vol_lbl.setText(f"{vol}%")
        updated = {
            "theme": str(self.theme_combo.currentData() or "dark"),
            "colorblind": self.colorblind_chk.isChecked(),
            "font_size": self.font_spin.value(),
            "dyslexia_font": self.dyslexia_chk.isChecked(),
            "hide_virtual_keyboard": self.hide_vk_chk.isChecked(),
            "layout_id": str(self.layout_combo.currentData() or "qwerty"),
            "allow_backspace": self.backspace_chk.isChecked(),
            "stop_on_error": self.stop_err_chk.isChecked(),
            "sound_enabled": self.sound_chk.isChecked(),
            "sound_volume": vol,
            "break_reminder_minutes": int(self.break_combo.currentData() or 0),
        }
        self.settings.update(updated)
        self.settings_changed.emit(dict(self.settings))

    def _save_profile_info(self) -> None:
        self.db.update_profile(
            self.active_profile_id,
            name=self.prof_name_edit.text().strip(),
            avatar=self.prof_avatar_combo.currentText(),
            daily_goal_minutes=self.prof_goal_spin.value(),
        )
        self.profile_updated.emit()

    def _export_json(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Export Progress JSON", "typemaster_backup.json", "JSON Files (*.json)"
        )
        if not path_str:
            return
        data = self.db.export_profile_json(self.active_profile_id)
        Path(path_str).write_text(json.dumps(data, indent=2), encoding="utf-8")
        QMessageBox.information(self, "Export Complete", f"Progress exported to:\n{path_str}")

    def _import_json(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, "Import Progress JSON", "", "JSON Files (*.json)"
        )
        if not path_str:
            return
        try:
            payload = json.loads(Path(path_str).read_text(encoding="utf-8"))
            new_pid = self.db.import_profile_json(payload)
            self.profile_imported.emit(new_pid)
            QMessageBox.information(self, "Import Complete", "Profile imported and activated.")
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", f"Could not import JSON:\n{exc}")

    def _export_csv(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Export Test Results CSV", "typemaster_results.csv", "CSV Files (*.csv)"
        )
        if not path_str:
            return
        rows = self.db.get_test_history(self.active_profile_id, limit=5000)
        fields = [
            "created_at", "mode", "stage_id", "duration_seconds",
            "gross_wpm", "net_wpm", "cpm", "accuracy", "error_count", "consistency", "passed", "stars", "notes",
        ]
        with Path(path_str).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for r in rows:
                writer.writerow({k: r.get(k, "") for k in fields})
        QMessageBox.information(self, "CSV Export Complete", f"Exported {len(rows)} records to:\n{path_str}")
