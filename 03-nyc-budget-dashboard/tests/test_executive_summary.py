"""The figures and dates on the Executive Summary page. Run with: python -m unittest discover tests"""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from tableau import build_workbook as wb


def move(item, amount, pct="0.1"):
    return {"item": item, "change_amount": str(amount), "change_pct": pct}


class ExecutiveSummaryTest(unittest.TestCase):
    def test_answer_names_the_largest_move_each_way(self):
        rows = [move("A", 1e9), move("B", 3e9, ""), move("C", -2e9, "-0.05")]
        self.assertEqual(wb.biggest_moves(rows), "Largest increase: B (+$3.0B). Largest decrease: C (-$2.0B, -5.0%).")

    def test_answer_leaves_out_a_direction_nothing_moved_in(self):
        self.assertEqual(wb.biggest_moves([move("A", -1e9, "-0.1")]), "Largest decrease: A (-$1.0B, -10.0%).")

    def test_growth_is_compared_with_the_average_of_earlier_years(self):
        city = [{"fiscal_year": y, "adopted_yoy_growth_pct": g} for y, g in
                [("2024", ""), ("2025", "0.02"), ("2026", "0.04"), ("2027", "0.09")]]
        self.assertEqual(wb.growth_answer(city),
                         "FY2027 grew +9.0%. The average for FY2025 to FY2026 was +3.0% a year.")

    def test_tiles_name_the_year_they_use(self):
        tiles = wb.city_calcs(2027, 2026)
        for name, year in [("adopted", 2027), ("growth", 2027), ("modified", 2026), ("variance", 2026)]:
            caption, formula, *_ = tiles[f"Calculation_kpi_{name}"]
            self.assertIn(f"[fiscal_year] = {year} ", formula)
            self.assertIn("2026" if name != "adopted" else "2027", caption)

    def test_refresh_date_ignores_failed_and_unchanged_runs(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wb, "RUN_LOG", Path(tmp) / "log.csv"):
            self.assertIsNone(wb.last_refresh())
            wb.RUN_LOG.write_text("finished_at,status\n2027-01-12T02:00:00Z,updated\n"
                                  "2027-01-19T15:00:00Z,no_change\n2027-01-26T15:00:00Z,failed\n")
            self.assertEqual(wb.last_refresh(), date(2027, 1, 11))  # 9 pm on the 11th in New York


if __name__ == "__main__":
    unittest.main()
