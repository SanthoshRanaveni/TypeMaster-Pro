"""Real-time typing metrics calculations and scoring helpers."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


@dataclass(frozen=True)
class MetricsSnapshot:
    """Immutable snapshot of typing performance at a point in time."""

    gross_wpm: float
    net_wpm: float
    cpm: float
    accuracy: float
    error_count: int
    uncorrected_errors: int
    elapsed_seconds: float
    consistency: float
    total_keystrokes: int
    correct_keystrokes: int
    progress_ratio: float


def calculate_gross_wpm(total_chars: int, elapsed_seconds: float) -> float:
    """Compute gross words per minute using the standard 5-character word unit."""
    if total_chars <= 0 or elapsed_seconds <= 0.0:
        return 0.0
    minutes = elapsed_seconds / 60.0
    return (total_chars / 5.0) / minutes


def calculate_net_wpm(
    total_chars: int, uncorrected_errors: int, elapsed_seconds: float
) -> float:
    """Compute net WPM by subtracting uncorrected errors per minute from gross WPM."""
    if total_chars <= 0 or elapsed_seconds <= 0.0:
        return 0.0
    minutes = elapsed_seconds / 60.0
    gross = (total_chars / 5.0) / minutes
    penalty = max(0, uncorrected_errors) / minutes
    return max(0.0, gross - penalty)


def calculate_cpm(correct_chars: int, elapsed_seconds: float) -> float:
    """Compute correct characters per minute."""
    if correct_chars <= 0 or elapsed_seconds <= 0.0:
        return 0.0
    minutes = elapsed_seconds / 60.0
    return correct_chars / minutes


def calculate_accuracy(correct_keystrokes: int, total_keystrokes: int) -> float:
    """Compute keystroke accuracy percentage in [0.0, 100.0]."""
    if total_keystrokes <= 0:
        return 100.0
    ratio = max(0.0, min(1.0, correct_keystrokes / total_keystrokes))
    return ratio * 100.0


def calculate_consistency(latencies_ms: Sequence[float]) -> float:
    """Compute typing rhythm consistency (0-100%) from inter-key latencies.

    Uses 1 - coefficient of variation (stdev / mean), clamped to [0, 100].
    """
    valid = [float(x) for x in latencies_ms if x > 0.0]
    if len(valid) < 2:
        return 100.0
    mean = sum(valid) / len(valid)
    if mean <= 0.0:
        return 100.0
    variance = sum((x - mean) ** 2 for x in valid) / len(valid)
    stdev = math.sqrt(variance)
    cv = stdev / mean
    score = max(0.0, min(1.0, 1.0 - cv)) * 100.0
    return score


def calculate_stars(
    net_wpm: float,
    accuracy: float,
    min_wpm: float,
    min_accuracy: float,
) -> int:
    """Return 0-3 stars based on passing thresholds and mastery margins."""
    if net_wpm < min_wpm or accuracy < min_accuracy:
        return 0
    if net_wpm >= min_wpm * 1.5 and accuracy >= min(99.5, min_accuracy + 7.0):
        return 3
    if net_wpm >= min_wpm * 1.25 and accuracy >= min(99.0, min_accuracy + 4.0):
        return 2
    return 1


def format_duration(seconds: float) -> str:
    """Format elapsed seconds as MM:SS."""
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"
