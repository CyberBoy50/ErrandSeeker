"""Tests for errandseeker.review and the CLI end-to-end."""

import sys
import tempfile
import unittest
from datetime import date
from io import StringIO
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from errandseeker.cli import main  # noqa: E402
from errandseeker.review import build_digest  # noqa: E402
from errandseeker.tasks import add_task  # noqa: E402

REF = date(2026, 11, 28)
INV = [{"id": "INV-001", "client": "Acme", "email": "a@x.com", "amount": 450.0,
        "currency": "USD", "due_date": "2026-11-20", "status": "unpaid",
        "description": ""}]


class TestReview(unittest.TestCase):
    def test_digest_counts(self):
        with tempfile.TemporaryDirectory() as d:
            store = Path(d) / "tasks.json"
            add_task(store, "Late task", due="2026-11-20", priority="high")
            add_task(store, "Soon task", due="2026-11-29", priority="medium")
            text = build_digest(task_store=store, invoices=INV, as_of=REF)
            self.assertIn("Daily Digest", text)
            self.assertIn("Late task", text)
            self.assertIn("INV-001", text)
            self.assertIn("Top priority", text)

    def test_digest_empty_is_calm(self):
        with tempfile.TemporaryDirectory() as d:
            text = build_digest(task_store=Path(d) / "tasks.json", invoices=[], as_of=REF)
            self.assertIn("Open tasks: 0", text)
            self.assertIn("Nothing open", text)


def _run_cli(args, tmpdir):
    """Run main() with a temp data dir, capturing stdout/stderr."""
    full = ["--data-dir", str(Path(tmpdir) / "data")] + args
    with mock.patch("sys.stdout", new_callable=StringIO) as out, \
         mock.patch("sys.stderr", new_callable=StringIO) as err:
        code = main(full)
    return code, out.getvalue(), err.getvalue()


class TestCLI(unittest.TestCase):
    def test_brief_command(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "n.txt"
            src.write_text("Kickoff\nAttendees: Sara\nAgenda: budget\n", encoding="utf-8")
            code, out, _ = _run_cli(["brief", "--input", str(src)], d)
            self.assertEqual(code, 0)
            self.assertIn("Call Brief", out)

    def test_brief_saves_output(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "n.txt"
            outp = Path(d) / "brief.md"
            src.write_text("Kickoff\nAttendees: Sara\n", encoding="utf-8")
            code, _, _ = _run_cli(["brief", "--input", str(src), "--output", str(outp)], d)
            self.assertEqual(code, 0)
            self.assertTrue(outp.exists())

    def test_invoice_command_and_chase(self):
        with tempfile.TemporaryDirectory() as d:
            inv = Path(d) / "inv.csv"
            inv.write_text("id,client,email,amount,currency,due_date,status,description\n"
                           "INV-001,Acme,a@x.com,450,USD,2026-11-20,unpaid,Deposit\n",
                           encoding="utf-8")
            code, out, _ = _run_cli(["invoice", "--file", str(inv), "--as-of", "2026-11-28"], d)
            self.assertEqual(code, 0)
            self.assertIn("INV-001", out)
            code, out, _ = _run_cli(["invoice", "--file", str(inv), "--chase",
                                     "--as-of", "2026-11-28"], d)
            self.assertEqual(code, 0)
            self.assertIn("DRAFT", out)

    def test_draft_command_saves_and_never_sends(self):
        with tempfile.TemporaryDirectory() as d:
            outp = Path(d) / "reply.txt"
            code, out, _ = _run_cli(["draft", "--to", "a@b.com", "--subject", "Hi",
                                     "--context", "Thanks!", "--output", str(outp)], d)
            self.assertEqual(code, 0)
            self.assertTrue(outp.exists())
            self.assertIn("NOT sent", out)

    def test_tasks_add_list_done_flow(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = _run_cli(["tasks", "add", "Call Acme", "--due", "2026-11-29",
                                     "--priority", "high"], d)
            self.assertEqual(code, 0)
            self.assertIn("#1", out)
            code, out, _ = _run_cli(["tasks", "list"], d)
            self.assertIn("Call Acme", out)
            code, out, _ = _run_cli(["tasks", "done", "1"], d)
            self.assertIn("Done #1", out)
            code, out, _ = _run_cli(["tasks", "list", "--status", "open"], d)
            self.assertNotIn("Call Acme", out)

    def test_tasks_remind(self):
        with tempfile.TemporaryDirectory() as d:
            _run_cli(["tasks", "add", "Late", "--due", "2026-11-20"], d)
            code, out, _ = _run_cli(["tasks", "remind", "--as-of", "2026-11-28"], d)
            self.assertEqual(code, 0)
            self.assertIn("OVERDUE", out)

    def test_review_command(self):
        with tempfile.TemporaryDirectory() as d:
            _run_cli(["tasks", "add", "Ship it", "--due", "2026-11-29"], d)
            code, out, _ = _run_cli(["review", "--as-of", "2026-11-28"], d)
            self.assertEqual(code, 0)
            self.assertIn("Daily Digest", out)
            self.assertIn("Ship it", out)

    def test_missing_file_returns_error_code(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = _run_cli(["brief", "--input", str(Path(d) / "nope.txt")], d)
            self.assertEqual(code, 2)
            self.assertIn("error", err)

    def test_bad_date_returns_error_code(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = _run_cli(["tasks", "add", "X", "--due", "tomorrow"], d)
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
