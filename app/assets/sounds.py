"""Offline synthesized keystroke and feedback sounds using QtMultimedia."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import wave

from PySide6.QtCore import QUrl

from app.data.db import get_user_data_dir

try:
    from PySide6.QtMultimedia import QSoundEffect
except Exception:  # pragma: no cover - fallback if audio plugin missing
    QSoundEffect = None  # type: ignore[assignment,misc]


def _write_wav(path: Path, samples: list[float], sample_rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def _ensure_sound_files(sound_dir: Path) -> dict[str, Path]:
    click_path = sound_dir / "click.wav"
    error_path = sound_dir / "error.wav"
    complete_path = sound_dir / "complete.wav"
    sr = 22050

    if not click_path.exists():
        # Crisp 22ms soft mechanical key click
        n = int(sr * 0.022)
        samples = [
            math.sin(2.0 * math.pi * 920.0 * (i / sr)) * math.exp(-i / (sr * 0.005)) * 0.35
            for i in range(n)
        ]
        _write_wav(click_path, samples, sr)

    if not error_path.exists():
        # Gentle 90ms low tone for error
        n = int(sr * 0.09)
        samples = [
            math.sin(2.0 * math.pi * 210.0 * (i / sr)) * math.exp(-i / (sr * 0.03)) * 0.45
            for i in range(n)
        ]
        _write_wav(error_path, samples, sr)

    if not complete_path.exists():
        # Two-note pleasant chime
        n1 = int(sr * 0.12)
        n2 = int(sr * 0.22)
        s1 = [
            math.sin(2.0 * math.pi * 523.25 * (i / sr)) * math.exp(-i / (sr * 0.05)) * 0.35
            for i in range(n1)
        ]
        s2 = [
            math.sin(2.0 * math.pi * 659.25 * (i / sr)) * math.exp(-i / (sr * 0.08)) * 0.38
            for i in range(n2)
        ]
        _write_wav(complete_path, s1 + s2, sr)

    return {"click": click_path, "error": error_path, "complete": complete_path}


class SoundManager:
    """Plays optional offline keystroke and completion sounds with volume control."""

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.enabled: bool = True
        self.volume: float = 0.65
        self._effects: dict[str, object] = {}

        base_dir = cache_dir or (get_user_data_dir() / "sounds")
        try:
            files = _ensure_sound_files(base_dir)
            if QSoundEffect is not None:
                for key, wav_path in files.items():
                    eff = QSoundEffect()
                    eff.setSource(QUrl.fromLocalFile(str(wav_path)))
                    eff.setVolume(self.volume)
                    self._effects[key] = eff
        except Exception:
            self._effects.clear()

    def set_config(self, enabled: bool, volume_percent: int) -> None:
        self.enabled = enabled
        self.volume = max(0.0, min(1.0, volume_percent / 100.0))
        for eff in self._effects.values():
            try:
                eff.setVolume(self.volume)  # type: ignore[attr-defined]
            except Exception:
                pass

    def play(self, name: str) -> None:
        if not self.enabled or self.volume <= 0.0:
            return
        eff = self._effects.get(name)
        if eff is not None:
            try:
                eff.play()  # type: ignore[attr-defined]
            except Exception:
                pass
