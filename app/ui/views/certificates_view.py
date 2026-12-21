"""Certificates View: preview and export printable PDF typing certificates."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.pdf_export import export_certificate_pdf, render_certificate
from app.data.db import Database
from app.ui.styles import ThemePalette


class _CertificatePreview(QWidget):
    """Live QPainter preview of the PDF certificate."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(340)
        self.data = {
            "name": "Typist",
            "net_wpm": 0.0,
            "gross_wpm": 0.0,
            "accuracy": 100.0,
            "duration": "1 minute",
            "date": date.today().isoformat(),
            "test_type": "Typing Speed Test",
        }

    def set_data(self, **kwargs) -> None:
        self.data.update(kwargs)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        # Maintain 11:8.5 landscape aspect ratio centered
        w = float(self.width())
        h = float(self.height())
        aspect = 11.0 / 8.5
        if w / max(1.0, h) > aspect:
            draw_h = h - 12
            draw_w = draw_h * aspect
        else:
            draw_w = w - 12
            draw_h = draw_w / aspect
        x = (w - draw_w) / 2.0
        y = (h - draw_h) / 2.0
        painter.translate(x, y)
        render_certificate(
            painter,
            QRectF(0, 0, draw_w, draw_h),
            recipient_name=str(self.data["name"]),
            net_wpm=float(self.data["net_wpm"]),
            gross_wpm=float(self.data["gross_wpm"]),
            accuracy=float(self.data["accuracy"]),
            duration_label=str(self.data["duration"]),
            date_label=str(self.data["date"]),
            test_type=str(self.data["test_type"]),
        )


class CertificatesView(QWidget):
    """View for customizing, previewing, and exporting PDF certificates."""

    def __init__(self, db: Database, palette: ThemePalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.palette = palette
        self._records: list[dict] = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(2)
        title = QLabel("Typing Certificates")
        title.setObjectName("PageTitle")
        sub = QLabel("Preview and export printable PDF certificates from your completed speed tests or personal best.")
        sub.setObjectName("MutedLabel")
        t_box.addWidget(title)
        t_box.addWidget(sub)
        hdr.addLayout(t_box)
        hdr.addStretch(1)

        self.export_btn = QPushButton("Export PDF Certificate")
        self.export_btn.setObjectName("PrimaryButton")
        self.export_btn.clicked.connect(self._export_pdf)
        hdr.addWidget(self.export_btn)
        root.addLayout(hdr)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Recipient Name:"))
        self.name_edit = QLineEdit()
        controls.addWidget(self.name_edit, 1)

        controls.addWidget(QLabel("Result Record:"))
        self.record_combo = QComboBox()
        self.record_combo.currentIndexChanged.connect(self._on_record_selected)
        controls.addWidget(self.record_combo, 2)
        self.name_edit.textChanged.connect(lambda txt: self.preview.set_data(name=txt or "Typist"))
        root.addLayout(controls)

        self.preview = _CertificatePreview()
        root.addWidget(self.preview, 1)

    def load_from_test_payload(self, profile_name: str, payload: dict) -> None:
        """Pre-fill preview directly after finishing a Speed Test."""
        self.name_edit.setText(profile_name)
        self.preview.set_data(
            name=profile_name,
            net_wpm=float(payload.get("net_wpm", 0.0)),
            gross_wpm=float(payload.get("gross_wpm", 0.0)),
            accuracy=float(payload.get("accuracy", 100.0)),
            duration=str(payload.get("duration_label", "1 minute")),
            date=date.today().isoformat(),
            test_type=str(payload.get("test_type", "Typing Speed Test")),
        )

    def refresh(self, profile_id: int) -> None:
        prof = self.db.get_profile(profile_id)
        if prof:
            self.name_edit.setText(str(prof["name"]))

        history = self.db.get_test_history(profile_id, limit=30)
        self._records = history
        self.record_combo.blockSignals(True)
        self.record_combo.clear()
        if not history:
            self.record_combo.addItem("Sample Preview (Take a test to populate real scores)", -1)
            self.preview.set_data(
                name=self.name_edit.text() or "Typist",
                net_wpm=45.0,
                gross_wpm=48.0,
                accuracy=96.5,
                duration="1 minute",
                date=date.today().isoformat(),
                test_type="Typing Speed Test",
            )
        else:
            for idx, r in enumerate(history):
                label = (
                    f"{r['created_at'][:10]} • {r['mode']} • "
                    f"{r['net_wpm']:.1f} WPM ({r['accuracy']:.1f}%)"
                )
                self.record_combo.addItem(label, idx)
            self._apply_record(history[0])
        self.record_combo.blockSignals(False)

    def _on_record_selected(self) -> None:
        idx = self.record_combo.currentData()
        if idx is not None and 0 <= int(idx) < len(self._records):
            self._apply_record(self._records[int(idx)])

    def _apply_record(self, r: dict) -> None:
        secs = int(round(float(r.get("duration_seconds", 60.0))))
        dur_lbl = f"{secs // 60} min" if secs >= 60 and secs % 60 == 0 else f"{secs} sec"
        self.preview.set_data(
            name=self.name_edit.text() or "Typist",
            net_wpm=float(r.get("net_wpm", 0.0)),
            gross_wpm=float(r.get("gross_wpm", 0.0)),
            accuracy=float(r.get("accuracy", 100.0)),
            duration=dur_lbl,
            date=str(r.get("created_at", date.today().isoformat()))[:10],
            test_type="Typing Speed Test" if r.get("mode") == "speed_test" else "TypeMaster Assessment",
        )

    def _export_pdf(self) -> None:
        default_name = f"TypeMaster_Certificate_{self.name_edit.text().strip() or 'Typist'}.pdf"
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Save PDF Certificate", default_name, "PDF Files (*.pdf)"
        )
        if not path_str:
            return
        d = self.preview.data
        out = export_certificate_pdf(
            Path(path_str),
            recipient_name=str(d["name"]),
            net_wpm=float(d["net_wpm"]),
            gross_wpm=float(d["gross_wpm"]),
            accuracy=float(d["accuracy"]),
            duration_label=str(d["duration"]),
            date_label=str(d["date"]),
            test_type=str(d["test_type"]),
        )
        QMessageBox.information(self, "Certificate Saved", f"PDF certificate exported to:\n{out}")
