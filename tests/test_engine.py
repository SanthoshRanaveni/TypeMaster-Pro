"""Unit tests for TypingEngine keystroke processing, backspace, and stats."""

import unittest

from app.core.engine import CharState, TypingEngine


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class TestTypingEngine(unittest.TestCase):
    def test_basic_typing_and_completion(self) -> None:
        clock = FakeClock()
        engine = TypingEngine("ab c", clock=clock)
        self.assertFalse(engine.started)

        r1 = engine.process_char("a")
        self.assertTrue(r1.is_correct)
        self.assertTrue(engine.started)

        clock.advance(0.2)
        engine.process_char("b")
        clock.advance(0.2)
        engine.process_char(" ")
        clock.advance(0.2)
        r4 = engine.process_char("c")

        self.assertTrue(r4.finished)
        self.assertTrue(engine.finished)
        snap = engine.get_metrics(live_smoothing=False)
        self.assertAlmostEqual(snap.accuracy, 100.0)
        self.assertEqual(snap.error_count, 0)
        self.assertGreater(snap.gross_wpm, 0.0)

    def test_backspace_vs_stop_on_error(self) -> None:
        clock = FakeClock()
        engine = TypingEngine("abc", allow_backspace=True, stop_on_error=False, clock=clock)
        engine.process_char("x")
        self.assertEqual(engine.cursor, 1)
        self.assertEqual(engine.states[0], CharState.INCORRECT)
        self.assertEqual(engine.key_stats["a"].mistyped_for.get("x"), 1)

        self.assertTrue(engine.process_backspace())
        self.assertEqual(engine.cursor, 0)
        self.assertEqual(engine.states[0], CharState.PENDING)

        # Stop-on-error keeps cursor in place until fixed
        engine.set_mode(allow_backspace=False, stop_on_error=True)
        res = engine.process_char("z")
        self.assertTrue(res.blocked_by_error)
        self.assertEqual(engine.cursor, 0)
        res2 = engine.process_char("a")
        self.assertFalse(res2.blocked_by_error)
        self.assertEqual(engine.cursor, 1)

    def test_pause_excludes_paused_time(self) -> None:
        clock = FakeClock()
        engine = TypingEngine("ab", clock=clock)
        engine.process_char("a")
        clock.advance(1.0)
        engine.pause()
        clock.advance(10.0)
        engine.resume()
        clock.advance(1.0)
        engine.process_char("b")
        self.assertAlmostEqual(engine.elapsed_seconds(), 2.0, places=4)

    def test_snapshot_restore_and_newline_mistyped_tracking(self) -> None:
        clock = FakeClock()
        engine = TypingEngine("a\nb", clock=clock)
        engine.process_char("s")  # mistyped 's' instead of 'a'
        clock.advance(0.5)
        engine.process_char("\n")
        snap_dict = engine.snapshot_state()

        restored = TypingEngine()
        restored.restore_state(snap_dict)
        self.assertEqual(restored.cursor, 2)
        self.assertEqual(restored.error_count, 1)
        self.assertEqual(engine.key_stats["a"].mistyped_for.get("s"), 1)
        res = restored.process_char("b")
        self.assertTrue(res.finished)


if __name__ == "__main__":
    unittest.main()
