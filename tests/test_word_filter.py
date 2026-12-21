"""Unit tests for row-based word filtering, seed fallback, and practice generation."""

import random
import unittest

from app.core.word_filter import (
    filter_words_for_charset,
    generate_practice_text,
    get_stage_word_pool,
    stage_allowed_and_priority_letters,
)
from app.data.word_lists import load_common_words


class TestWordFilter(unittest.TestCase):
    def test_common_words_loaded_and_large(self) -> None:
        words = load_common_words()
        self.assertGreaterEqual(len(words), 8000)

    def test_filter_words_strict_charset_and_priority(self) -> None:
        sample = ["dad", "salad", "top", "ask", "all", "flask", "zebra", "a"]
        filtered = filter_words_for_charset(
            sample,
            allowed_chars=set("asdfghjkl"),
            priority_chars=set("fk"),
            min_len=2,
            max_len=10,
        )
        # 'top' and 'zebra' excluded; 'a' excluded by min_len=2
        self.assertEqual(set(filtered), {"dad", "salad", "ask", "all", "flask"})
        # Words with 'f' or 'k' come before secondary words
        self.assertLess(filtered.index("flask"), filtered.index("dad"))
        self.assertLess(filtered.index("ask"), filtered.index("all"))

    def test_home_row_pool_only_uses_home_letters(self) -> None:
        pool, priority = get_stage_word_pool(1, "qwerty")
        allowed, _ = stage_allowed_and_priority_letters(1, "qwerty")
        self.assertGreaterEqual(len(pool), 25)
        self.assertEqual(len(pool), len(priority))
        for w in pool:
            self.assertTrue(set(w) <= allowed, f"Unexpected letter in home row word: {w}")

    def test_top_row_cumulative_charset(self) -> None:
        pool, _ = get_stage_word_pool(2, "qwerty")
        allowed, priority = stage_allowed_and_priority_letters(2, "qwerty")
        self.assertEqual(allowed, set("asdfghjklqwertyuiop"))
        self.assertEqual(priority, set("qwertyuiop"))
        for w in pool[:200]:
            self.assertTrue(set(w) <= allowed)

    def test_seed_fallback_when_filter_matches_nothing(self) -> None:
        pool, _ = get_stage_word_pool(1, "qwerty", seed_override=["salad", "flask"])
        self.assertIn("salad", pool)
        self.assertIn("flask", pool)

    def test_practice_modes_and_modifiers(self) -> None:
        rng = random.Random(42)
        words_txt = generate_practice_text(1, "words", 15, layout_id="qwerty", rng=rng)
        self.assertEqual(len(words_txt.split()), 15)

        pairs_txt = generate_practice_text(1, "pairs", 12, layout_id="qwerty", rng=rng)
        self.assertEqual(len(pairs_txt.split()), 12)

        sent_txt = generate_practice_text(
            2, "sentences", 16, include_capitals=True, include_punctuation=True, rng=rng
        )
        self.assertTrue(sent_txt[0].isupper())
        self.assertTrue(sent_txt[-1] in ".!?")

        endless_txt = generate_practice_text(1, "endless", 10, rng=rng)
        self.assertGreaterEqual(len(endless_txt.split()), 60)

    def test_dvorak_layout_filtering(self) -> None:
        allowed, _ = stage_allowed_and_priority_letters(1, "dvorak")
        self.assertEqual(allowed, set("aoeuidhtns"))
        pool, _ = get_stage_word_pool(1, "dvorak")
        self.assertGreater(len(pool), 20)
        for w in pool[:100]:
            self.assertTrue(set(w) <= allowed)


if __name__ == "__main__":
    unittest.main()
