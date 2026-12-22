"""Unit tests for filing period classification and year-to-date quarter math."""

import unittest

from filing_periods import derive_standalone_quarters, period_type_for_span
from publish_checks import move_too_large, sanity_ok


class PeriodTypeTests(unittest.TestCase):
    def test_quarter_year_and_ytd(self) -> None:
        self.assertEqual(period_type_for_span("2026-07-01", "2026-09-30"), "quarter")
        self.assertEqual(period_type_for_span("2026-01-01", "2026-09-30"), "ytd")
        self.assertEqual(period_type_for_span("2025-01-01", "2025-12-31"), "year")
        self.assertEqual(period_type_for_span(None, "2026-09-30", instant=True), "point_in_time")


class DeriveQuarterTests(unittest.TestCase):
    def test_q3_cash_flow_is_ytd_minus_prior_ytd(self) -> None:
        rows = [
            {"period_start": "2026-01-01", "period_end": "2026-03-31", "value": 100},
            {"period_start": "2026-01-01", "period_end": "2026-06-30", "value": 250},
            {"period_start": "2026-01-01", "period_end": "2026-09-30", "value": 400},
        ]
        derived = {row["period_end"]: row["value"] for row in derive_standalone_quarters(rows)}
        self.assertEqual(derived["2026-03-31"], 100)
        self.assertEqual(derived["2026-06-30"], 150)
        self.assertEqual(derived["2026-09-30"], 150)


class PublishCheckTests(unittest.TestCase):
    def test_sanity_bands(self) -> None:
        self.assertTrue(sanity_ok("aisc_per_oz", 1339))
        self.assertFalse(sanity_ok("aisc_per_oz", 20))
        self.assertTrue(sanity_ok("cash_musd", 2866))

    def test_large_move_against_filing_value(self) -> None:
        self.assertTrue(move_too_large(100, 160, prior_is_filing=True))
        self.assertFalse(move_too_large(100, 120, prior_is_filing=True))
        self.assertFalse(move_too_large(100, 160, prior_is_filing=False))


if __name__ == "__main__":
    unittest.main()
