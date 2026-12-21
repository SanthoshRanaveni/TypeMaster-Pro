"""Unit tests for SQLite persistence, adaptive drills, and gamification badges."""

from pathlib import Path
import tempfile
import unittest

from app.core.adaptive import generate_adaptive_drill
from app.core.engine import TypingEngine
from app.core.gamification import evaluate_badges
from app.data.db import Database


class TestDatabaseAndGamification(unittest.TestCase):
    def test_persistence_and_badges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "unit.db"
            db = Database(db_path)
            try:
                prof = db.create_profile("Tester", "⌨️", 15)
                pid = int(prof["id"])

                text = "all fall salad flask glass halls ask dad"  # 40 chars, 3 'd's
                times = iter([i * 0.075 for i in range(len(text) + 2)])
                eng = TypingEngine(text, clock=times.__next__)
                for ch in text:
                    eng.process_char("x" if ch == "d" else ch)

                snap = eng.get_metrics(live_smoothing=False)
                self.assertGreaterEqual(snap.net_wpm, 40.0)
                db.record_lesson_attempt(pid, 1, "s1_fj", snap, passed=True, stars=3)
                db.record_test_result(pid, "lesson", 1, 3.0, snap, passed=True, stars=3)
                db.record_engine_key_stats(pid, eng)
                db.update_streak_and_xp(pid, 50)
                badges = evaluate_badges(db, pid, snapshot=snap)
                badge_ids = {b.badge_id for b in badges}
                self.assertIn("first_session", badge_ids)
                self.assertIn("speed_40", badge_ids)

                drill, weak_keys, _ = generate_adaptive_drill(db, pid, word_count=12)
                self.assertIn("d", weak_keys)
                self.assertEqual(len(drill.split()), 12)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
