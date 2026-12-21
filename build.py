"""PyInstaller single-file Windows .exe build script for TypeMaster Pro."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from PySide6.QtGui import QGuiApplication

from app.assets.icon import ensure_ico_file


def build_exe() -> int:
    """Generate icon asset and invoke PyInstaller to produce dist/TypeMasterPro.exe."""
    root = Path(__file__).resolve().parent
    ico_path = root / "app" / "assets" / "app.ico"
    words_path = root / "app" / "data" / "common_words.txt"

    if not words_path.exists():
        raise FileNotFoundError(f"Missing word list asset: {words_path}")

    # QPixmap requires a QGuiApplication instance
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    ensure_ico_file(ico_path)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "TypeMasterPro",
        "--icon",
        str(ico_path),
        "--add-data",
        f"{words_path};app/data",
        "--exclude-module",
        "PySide6.QtWebEngineCore",
        "--exclude-module",
        "PySide6.QtWebEngineWidgets",
        "--exclude-module",
        "PySide6.QtWebEngineQuick",
        "--exclude-module",
        "PySide6.Qt3DCore",
        "--exclude-module",
        "PySide6.Qt3DRender",
        "--exclude-module",
        "PySide6.QtQuick",
        "--exclude-module",
        "PySide6.QtQml",
        str(root / "main.py"),
    ]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(root))


if __name__ == "__main__":
    raise SystemExit(build_exe())
