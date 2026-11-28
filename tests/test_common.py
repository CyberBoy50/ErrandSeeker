"""Tests for errandseeker.common — dates, validation, JSON store."""

import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from errandseeker.common import (  # noqa: E402
    days_between, find_emails, is_due_soon, is_overdue, load_json, money,
    next_id, normalise_priority, normalise_tone, parse_date, save_json,
)


class TestParseDate(unittest.TestCase):
    def test_iso(self):
        self.assertEqual(parse_date("2026-11-28"), date(2026, 11, 28))

    def test_slash(self):
        self.assertEqual(parse_date("2026/11/28"), date(2026, 11, 28))

    def test_strips_whitespace(self):
        self.assertEqual(parse_date(" 2026-01-05 "), date(2026, 1, 5))

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            parse_date("28-11-2026")

    def test_impossible_raises(self):
        with self.assertRaises(ValueError):
            parse_date("2026-02-30")


class TestOverdueAndDueSoon(unittest.TestCase):
    def test_overdue_before_ref(self):
        self.assertTrue(is_overdue(date(2026, 11, 20), date(2026, 11, 28)))

    def test_not_overdue_on_due_date(self):
        self.assertFalse(is_overdue(date(2026, 11, 28), date(2026, 11, 28)))

    def test_not_overdue_in_future(self):
        self.assertFalse(is_overdue(date(2026, 12, 1), date(2026, 11, 28)))

    def test_due_soon_within_window(self):
        self.assertTrue(is_due_soon(date(2026, 11, 30), 3, date(2026, 11, 28)))

    def test_due_soon_outside_window(self):
        self.assertFalse(is_due_soon(date(2026, 12, 10), 3, date(2026, 11, 28)))

    def test_due_soon_excludes_past(self):
        self.assertFalse(is_due_soon(date(2026, 11, 20), 3, date(2026, 11, 28)))

    def test_days_between(self):
        self.assertEqual(days_between(date(2026, 11, 20), date(2026, 11, 28)), 8)
        self.assertEqual(days_between(date(2026, 11, 28), date(2026, 11, 20)), -8)


class TestValidation(unittest.TestCase):
    def test_priority_ok(self):
        self.assertEqual(normalise_priority("High"), "high")

    def test_priority_urgent_maps_to_high(self):
        self.assertEqual(normalise_priority("urgent"), "high")

    def test_priority_bad_raises(self):
        with self.assertRaises(ValueError):
            normalise_priority("critical-ish")

    def test_tone_ok(self):
        self.assertEqual(normalise_tone(" FORMAL "), "formal")

    def test_tone_bad_raises(self):
        with self.assertRaises(ValueError):
            normalise_tone("angry")


class TestMoneyAndEmails(unittest.TestCase):
    def test_money_plain(self):
        self.assertEqual(money("450.00"), 450.0)

    def test_money_with_commas_and_dollar(self):
        self.assertEqual(money("$1,250.50"), 1250.50)

    def test_money_numeric(self):
        self.assertEqual(money(85), 85.0)

    def test_find_emails_dedupes(self):
        found = find_emails("mail a@b.com and a@b.com and c@d.org")
        self.assertEqual(found, ["a@b.com", "c@d.org"])

    def test_find_emails_none(self):
        self.assertEqual(find_emails("no emails here"), [])


class TestJsonStore(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            save_json(p, {"a": [1, 2]})
            self.assertEqual(load_json(p, None), {"a": [1, 2]})

    def test_load_missing_returns_default(self):
        self.assertEqual(load_json(Path("/nonexistent-xyz.json"), []), [])

    def test_load_corrupt_returns_default(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text("{not json", encoding="utf-8")
            self.assertEqual(load_json(p, {"fallback": True}), {"fallback": True})

    def test_next_id_empty(self):
        self.assertEqual(next_id([]), 1)

    def test_next_id_max_plus_one(self):
        self.assertEqual(next_id([{"id": 2}, {"id": 5}]), 6)


if __name__ == "__main__":
    unittest.main()
