"""Tests for errandseeker.invoices."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from errandseeker.invoices import (  # noqa: E402
    chase_list, classify, days_overdue, due_soon_list, load_invoices,
    overdue_list, reminder_text, totals,
)

REF = date(2026, 11, 28)

CSV = """id,client,email,amount,currency,due_date,status,description
INV-001,Acme Studio,accounts@acme.example,450.00,USD,2026-11-20,unpaid,Deposit
INV-002,BakeShak,hello@bakeshak.example,120.00,USD,2026-11-30,unpaid,Logo
INV-003,Saba Salon,saba@example.com,200.00,USD,2026-10-15,paid,Booking page
INV-004,Late Co,late@example.com,50.00,USD,2026-12-20,unpaid,Future work
"""


def _load_csv(tmpdir):
    p = Path(tmpdir) / "inv.csv"
    p.write_text(CSV, encoding="utf-8")
    return load_invoices(p)


class TestLoadInvoices(unittest.TestCase):
    def test_csv_loads_four(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(_load_csv(d)), 4)

    def test_amount_parsed(self):
        with tempfile.TemporaryDirectory() as d:
            inv = _load_csv(d)[0]
            self.assertEqual(inv["amount"], 450.0)
            self.assertEqual(inv["client"], "Acme Studio")

    def test_json_loads(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "inv.json"
            p.write_text('[{"id":"J1","client":"X","amount":10,"due_date":"2026-11-01","status":"unpaid"}]', encoding="utf-8")
            rows = load_invoices(p)
            self.assertEqual(rows[0]["id"], "J1")

    def test_bad_extension_raises(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "inv.txt"
            p.write_text("hello", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_invoices(p)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_invoices(Path("/nope/inv.csv"))


class TestClassify(unittest.TestCase):
    def test_overdue(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(classify(_load_csv(d)[0], REF), "overdue")

    def test_due_soon(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(classify(_load_csv(d)[1], REF), "due_soon")

    def test_paid_stays_paid(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(classify(_load_csv(d)[2], REF), "paid")

    def test_future_is_unpaid(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(classify(_load_csv(d)[3], REF), "unpaid")


class TestListsAndTotals(unittest.TestCase):
    def test_overdue_list_sorted_by_due_date(self):
        with tempfile.TemporaryDirectory() as d:
            rows = _load_csv(d)
            self.assertEqual([r["id"] for r in overdue_list(rows, REF)], ["INV-001"])

    def test_due_soon_list(self):
        with tempfile.TemporaryDirectory() as d:
            rows = _load_csv(d)
            self.assertEqual([r["id"] for r in due_soon_list(rows, REF)], ["INV-002"])

    def test_totals(self):
        with tempfile.TemporaryDirectory() as d:
            t = totals(_load_csv(d), REF)
            self.assertEqual(t["overdue"], 450.0)
            self.assertEqual(t["paid"], 200.0)
            self.assertEqual(t["count"], 4)

    def test_days_overdue(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(days_overdue(_load_csv(d)[0], REF), 8)


class TestReminders(unittest.TestCase):
    def test_overdue_reminder_names_invoice_and_days(self):
        with tempfile.TemporaryDirectory() as d:
            text = reminder_text(_load_csv(d)[0], as_of=REF)
            self.assertIn("INV-001", text)
            self.assertIn("8 day", text)
            self.assertIn("DRAFT ONLY", text)

    def test_friendly_vs_firm_differ(self):
        with tempfile.TemporaryDirectory() as d:
            inv = _load_csv(d)[0]
            self.assertNotEqual(reminder_text(inv, "friendly", REF),
                                reminder_text(inv, "firm", REF))

    def test_chase_list_includes_overdue_and_draft(self):
        with tempfile.TemporaryDirectory() as d:
            text = chase_list(_load_csv(d), as_of=REF)
            self.assertIn("INV-001", text)
            self.assertIn("Overdue: 1", text)
            self.assertIn("DRAFT", text)

    def test_chase_list_empty_when_nothing_due(self):
        text = chase_list([{"id": "P1", "client": "X", "email": "", "amount": 5.0,
                            "currency": "USD", "due_date": "2027-01-01",
                            "status": "paid", "description": ""}], as_of=REF)
        self.assertIn("Nothing to chase", text)


if __name__ == "__main__":
    unittest.main()
