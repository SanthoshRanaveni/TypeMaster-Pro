"""Unit tests for typing metrics calculations."""

import unittest

from app.core.metrics import (
    calculate_accuracy,
    calculate_consistency,
    calculate_cpm,
    calculate_gross_wpm,
    calculate_net_wpm,
    calculate_stars,
    format_duration,
)


class TestMetrics(unittest.TestCase):
    def test_gross_wpm(self) -> None:
        self.assertAlmostEqual(calculate_gross_wpm(250, 60.0), 50.0)
        self.assertAlmostEqual(calculate_gross_wpm(0, 60.0), 0.0)
        self.assertAlmostEqual(calculate_gross_wpm(100, 0.0), 0.0)

    def test_net_wpm(self) -> None:
        # 250 chars in 60s = 50 gross WPM; 5 uncorrected errors -> 45 net WPM
        self.assertAlmostEqual(calculate_net_wpm(250, 5, 60.0), 45.0)
        # Never negative
        self.assertAlmostEqual(calculate_net_wpm(10, 20, 60.0), 0.0)

    def test_cpm_and_accuracy(self) -> None:
        self.assertAlmostEqual(calculate_cpm(300, 60.0), 300.0)
        self.assertAlmostEqual(calculate_accuracy(95, 100), 95.0)
        self.assertAlmostEqual(calculate_accuracy(0, 0), 100.0)

    def test_consistency(self) -> None:
        self.assertAlmostEqual(calculate_consistency([100.0, 100.0, 100.0]), 100.0)
        self.assertLess(calculate_consistency([50.0, 300.0, 50.0, 300.0]), 50.0)

    def test_stars_and_duration(self) -> None:
        self.assertEqual(calculate_stars(19.0, 95.0, 20.0, 90.0), 0)
        self.assertEqual(calculate_stars(20.0, 90.0, 20.0, 90.0), 1)
        self.assertEqual(calculate_stars(25.0, 94.0, 20.0, 90.0), 2)
        self.assertEqual(calculate_stars(30.0, 97.0, 20.0, 90.0), 3)
        self.assertEqual(format_duration(125), "02:05")


if __name__ == "__main__":
    unittest.main()
