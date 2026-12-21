"""Live typing engine capturing keystrokes, errors, latencies, and bigrams."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import time
from typing import Callable

from app.core.metrics import (
    MetricsSnapshot,
    calculate_accuracy,
    calculate_consistency,
    calculate_cpm,
    calculate_gross_wpm,
    calculate_net_wpm,
)


class CharState(str, Enum):
    """Visual/logical state of a target character position."""

    PENDING = "pending"
    CORRECT = "correct"
    INCORRECT = "incorrect"


@dataclass
class KeyStatAccumulator:
    """In-session per-key accuracy and latency accumulator."""

    attempts: int = 0
    errors: int = 0
    total_latency_ms: float = 0.0
    latency_samples: int = 0
    mistyped_for: dict[str, int] = field(default_factory=dict)

    @property
    def avg_latency_ms(self) -> float:
        if self.latency_samples == 0:
            return 0.0
        return self.total_latency_ms / self.latency_samples


@dataclass
class BigramStatAccumulator:
    """In-session per-bigram transition latency and error accumulator."""

    attempts: int = 0
    errors: int = 0
    total_latency_ms: float = 0.0
    latency_samples: int = 0

    @property
    def avg_latency_ms(self) -> float:
        if self.latency_samples == 0:
            return 0.0
        return self.total_latency_ms / self.latency_samples


@dataclass
class KeystrokeResult:
    """Outcome of a single processed key event."""

    accepted: bool
    is_correct: bool
    finished: bool
    cursor: int
    expected_char: str = ""
    typed_char: str = ""
    blocked_by_error: bool = False


class TypingEngine:
    """Stateful typing session engine with configurable backspace and stop-on-error."""

    def __init__(
        self,
        target_text: str = "",
        allow_backspace: bool = True,
        stop_on_error: bool = False,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._clock = clock or time.perf_counter
        self.allow_backspace = allow_backspace
        self.stop_on_error = stop_on_error
        self.target_text = ""
        self.states: list[CharState] = []
        self.typed_chars: list[str] = []
        self.cursor: int = 0
        self.started: bool = False
        self.finished: bool = False
        self.paused: bool = False
        self.blocked_on_error: bool = False

        self._start_time: float = 0.0
        self._end_time: float = 0.0
        self._pause_start: float = 0.0
        self._paused_total: float = 0.0
        self._last_key_time: float = 0.0
        self._prev_expected_char: str = ""

        self.total_keystrokes: int = 0
        self.correct_keystrokes: int = 0
        self.error_count: int = 0
        self.latencies_ms: list[float] = []
        self.key_stats: dict[str, KeyStatAccumulator] = {}
        self.bigram_stats: dict[str, BigramStatAccumulator] = {}

        self.reset(target_text)

    def reset(self, target_text: str) -> None:
        """Reset engine state for a new target passage."""
        self.target_text = target_text.replace("\r\n", "\n").replace("\r", "\n")
        length = len(self.target_text)
        self.states = [CharState.PENDING] * length
        self.typed_chars = [""] * length
        self.cursor = 0
        self.started = False
        self.finished = length == 0
        self.paused = False
        self.blocked_on_error = False

        self._start_time = 0.0
        self._end_time = 0.0
        self._pause_start = 0.0
        self._paused_total = 0.0
        self._last_key_time = 0.0
        self._prev_expected_char = ""

        self.total_keystrokes = 0
        self.correct_keystrokes = 0
        self.error_count = 0
        self.latencies_ms.clear()
        self.key_stats.clear()
        self.bigram_stats.clear()

    def set_mode(self, allow_backspace: bool, stop_on_error: bool) -> None:
        """Update backspace / stop-on-error rules mid-session or before start."""
        self.allow_backspace = allow_backspace
        self.stop_on_error = stop_on_error
        if not stop_on_error:
            self.blocked_on_error = False

    def pause(self) -> None:
        """Pause elapsed timer while preserving session progress."""
        if self.started and not self.finished and not self.paused:
            self.paused = True
            self._pause_start = self._clock()

    def resume(self) -> None:
        """Resume elapsed timer after a pause."""
        if self.paused:
            now = self._clock()
            self._paused_total += max(0.0, now - self._pause_start)
            self._pause_start = 0.0
            self.paused = False
            # Reset inter-key baseline so pause time doesn't skew latency.
            self._last_key_time = now

    def elapsed_seconds(self) -> float:
        """Return active typing duration in seconds (excluding paused time)."""
        if not self.started:
            return 0.0
        if self.finished:
            end = self._end_time
        elif self.paused:
            end = self._pause_start
        else:
            end = self._clock()
        return max(0.0, end - self._start_time - self._paused_total)

    def current_expected_char(self) -> str:
        """Return the character at the caret, or empty string if finished."""
        if 0 <= self.cursor < len(self.target_text):
            return self.target_text[self.cursor]
        return ""

    def uncorrected_error_count(self) -> int:
        """Count characters currently marked incorrect behind the caret."""
        return sum(1 for state in self.states[: self.cursor] if state == CharState.INCORRECT)

    def process_backspace(self) -> bool:
        """Handle Backspace when allowed; returns True if cursor moved back."""
        if self.finished or self.paused or not self.allow_backspace:
            return False
        if self.stop_on_error and self.blocked_on_error:
            # In stop-on-error mode, caret did not advance; clearing blocked flag lets user retry.
            self.blocked_on_error = False
            if 0 <= self.cursor < len(self.states):
                self.states[self.cursor] = CharState.PENDING
                self.typed_chars[self.cursor] = ""
            return True
        if self.cursor <= 0:
            return False
        self.cursor -= 1
        self.states[self.cursor] = CharState.PENDING
        self.typed_chars[self.cursor] = ""
        self.blocked_on_error = False
        return True

    def process_char(self, typed_char: str) -> KeystrokeResult:
        """Process a single typed character (including '\\n' for Enter)."""
        if not typed_char or self.finished or self.paused:
            return KeystrokeResult(
                accepted=False, is_correct=False, finished=self.finished, cursor=self.cursor
            )

        if self.cursor >= len(self.target_text):
            self.finished = True
            return KeystrokeResult(
                accepted=False, is_correct=False, finished=True, cursor=self.cursor
            )

        now = self._clock()
        if not self.started:
            self.started = True
            self._start_time = now
            self._last_key_time = now
            latency_ms = 0.0
        else:
            latency_ms = max(0.0, (now - self._last_key_time) * 1000.0)
            self._last_key_time = now

        expected = self.target_text[self.cursor]
        is_correct = typed_char == expected

        self.total_keystrokes += 1
        if latency_ms > 0.0 and latency_ms < 5000.0:
            self.latencies_ms.append(latency_ms)

        self._record_key_and_bigram(expected, typed_char, is_correct, latency_ms)

        if is_correct:
            self.correct_keystrokes += 1
            self.states[self.cursor] = CharState.CORRECT
            self.typed_chars[self.cursor] = typed_char
            self.blocked_on_error = False
            self._prev_expected_char = expected
            self.cursor += 1
            if self.cursor >= len(self.target_text):
                self.finished = True
                self._end_time = now
            return KeystrokeResult(
                accepted=True,
                is_correct=True,
                finished=self.finished,
                cursor=self.cursor,
                expected_char=expected,
                typed_char=typed_char,
            )

        # Incorrect keystroke
        self.error_count += 1
        self.states[self.cursor] = CharState.INCORRECT
        self.typed_chars[self.cursor] = typed_char

        if self.stop_on_error:
            self.blocked_on_error = True
            return KeystrokeResult(
                accepted=True,
                is_correct=False,
                finished=False,
                cursor=self.cursor,
                expected_char=expected,
                typed_char=typed_char,
                blocked_by_error=True,
            )

        self._prev_expected_char = expected
        self.cursor += 1
        if self.cursor >= len(self.target_text):
            self.finished = True
            self._end_time = now
        return KeystrokeResult(
            accepted=True,
            is_correct=False,
            finished=self.finished,
            cursor=self.cursor,
            expected_char=expected,
            typed_char=typed_char,
        )

    def force_finish(self) -> None:
        """Mark a timed session as complete at the current timestamp."""
        if not self.finished:
            if not self.started:
                now = self._clock()
                self.started = True
                self._start_time = now
                self._end_time = now
            elif self.paused:
                self.resume()
                self._end_time = self._clock()
            else:
                self._end_time = self._clock()
            self.finished = True

    def _record_key_and_bigram(
        self, expected: str, typed: str, is_correct: bool, latency_ms: float
    ) -> None:
        acc = self.key_stats.get(expected)
        if acc is None:
            acc = KeyStatAccumulator()
            self.key_stats[expected] = acc
        acc.attempts += 1
        if not is_correct:
            acc.errors += 1
            acc.mistyped_for[typed] = acc.mistyped_for.get(typed, 0) + 1
        if 0.0 < latency_ms < 5000.0:
            acc.total_latency_ms += latency_ms
            acc.latency_samples += 1

        if self._prev_expected_char and expected != "\n" and self._prev_expected_char != "\n":
            bigram = self._prev_expected_char + expected
            b_acc = self.bigram_stats.get(bigram)
            if b_acc is None:
                b_acc = BigramStatAccumulator()
                self.bigram_stats[bigram] = b_acc
            b_acc.attempts += 1
            if not is_correct:
                b_acc.errors += 1
            if 0.0 < latency_ms < 5000.0:
                b_acc.total_latency_ms += latency_ms
                b_acc.latency_samples += 1

    def get_metrics(self, live_smoothing: bool = True) -> MetricsSnapshot:
        """Compute current live or final metrics snapshot."""
        elapsed = self.elapsed_seconds()
        effective_elapsed = elapsed
        if live_smoothing and self.started and not self.finished and self.total_keystrokes > 0:
            effective_elapsed = max(elapsed, 0.5)

        uncorrected = self.uncorrected_error_count()
        typed_len = self.cursor
        correct_positions = sum(1 for s in self.states[: self.cursor] if s == CharState.CORRECT)
        gross = calculate_gross_wpm(typed_len, effective_elapsed)
        net = calculate_net_wpm(typed_len, uncorrected, effective_elapsed)
        cpm = calculate_cpm(correct_positions, effective_elapsed)
        accuracy = calculate_accuracy(self.correct_keystrokes, self.total_keystrokes)
        consistency = calculate_consistency(self.latencies_ms)
        total_len = len(self.target_text)
        progress = (self.cursor / total_len) if total_len > 0 else 1.0

        return MetricsSnapshot(
            gross_wpm=gross,
            net_wpm=net,
            cpm=cpm,
            accuracy=accuracy,
            error_count=self.error_count,
            uncorrected_errors=uncorrected,
            elapsed_seconds=elapsed,
            consistency=consistency,
            total_keystrokes=self.total_keystrokes,
            correct_keystrokes=self.correct_keystrokes,
            progress_ratio=progress,
        )

    def snapshot_state(self) -> dict:
        """Serialize active session state so it can be paused and resumed later."""
        return {
            "target_text": self.target_text,
            "states": [s.value for s in self.states],
            "typed_chars": list(self.typed_chars),
            "cursor": self.cursor,
            "started": self.started,
            "finished": self.finished,
            "blocked_on_error": self.blocked_on_error,
            "elapsed_seconds": self.elapsed_seconds(),
            "total_keystrokes": self.total_keystrokes,
            "correct_keystrokes": self.correct_keystrokes,
            "error_count": self.error_count,
            "latencies_ms": list(self.latencies_ms),
            "allow_backspace": self.allow_backspace,
            "stop_on_error": self.stop_on_error,
            "prev_expected_char": self._prev_expected_char,
        }

    def restore_state(self, data: dict) -> None:
        """Restore a previously serialized typing session."""
        self.reset(data.get("target_text", ""))
        self.allow_backspace = bool(data.get("allow_backspace", True))
        self.stop_on_error = bool(data.get("stop_on_error", False))
        states = data.get("states", [])
        if len(states) == len(self.states):
            self.states = [CharState(s) for s in states]
        typed = data.get("typed_chars", [])
        if len(typed) == len(self.typed_chars):
            self.typed_chars = list(typed)
        self.cursor = int(data.get("cursor", 0))
        self.started = bool(data.get("started", False))
        self.finished = bool(data.get("finished", False))
        self.blocked_on_error = bool(data.get("blocked_on_error", False))
        self.total_keystrokes = int(data.get("total_keystrokes", 0))
        self.correct_keystrokes = int(data.get("correct_keystrokes", 0))
        self.error_count = int(data.get("error_count", 0))
        self.latencies_ms = [float(x) for x in data.get("latencies_ms", [])]
        self._prev_expected_char = str(data.get("prev_expected_char", ""))

        prior_elapsed = float(data.get("elapsed_seconds", 0.0))
        now = self._clock()
        if self.started:
            self._start_time = now - prior_elapsed
            self._last_key_time = now
            self._paused_total = 0.0
            if self.finished:
                self._end_time = now
