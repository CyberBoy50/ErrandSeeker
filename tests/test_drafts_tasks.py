"""Tests for errandseeker.drafts and errandseeker.tasks."""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from errandseeker.drafts import draft_email, draft_from_brief, save_draft  # noqa: E402
from errandseeker.tasks import (  # noqa: E402
    add_task, complete_task, due_soon_tasks, list_tasks, load_tasks,
    overdue_tasks, reminders, remove_task, render_task_list,
)

REF = date(2026, 11, 28)


class TestDraftEmail(unittest.TestCase):
    def test_basic_draft(self):
        text = draft_email(to="bilal@example.com", subject="Re: Kickoff",
                           context="Budget approved.", tone="friendly")
        self.assertIn("To: bilal@example.com", text)
        self.assertIn("Subject: Re: Kickoff", text)
        self.assertIn("Budget approved.", text)
        self.assertIn("DRAFT ONLY", text)

    def test_tones_change_greeting_and_closing(self):
        formal = draft_email(to="a@b.com", subject="S", context="x", tone="formal")
        friendly = draft_email(to="a@b.com", subject="S", context="x", tone="friendly")
        self.assertIn("Dear", formal)
        self.assertIn("Hi", friendly)
        self.assertNotEqual(formal, friendly)

    def test_points_included(self):
        text = draft_email(to="a@b.com", subject="S", context="",
                           tone="concise", points=["Ship Monday", "Confirm budget"])
        self.assertIn("Ship Monday", text)
        self.assertIn("Confirm budget", text)

    def test_bad_tone_raises(self):
        with self.assertRaises(ValueError):
            draft_email(to="a@b.com", subject="S", context="", tone="angry")

    def test_sender_appended(self):
        text = draft_email(to="a@b.com", subject="S", context="hi", sender="Cyber")
        self.assertIn("Cyber", text)

    def test_save_draft_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "drafts" / "r1.txt"
            save_draft("hello draft", out)
            self.assertEqual(out.read_text(encoding="utf-8"), "hello draft")

    def test_draft_from_brief_reuses_talking_points(self):
        brief = ("# Call Brief: Kickoff\n\n## Talking Points\n- Discuss: budget approval\n"
                 "- Confirm the launch date\n")
        text = draft_from_brief(brief, to="bilal@example.com", subject="Re: Kickoff")
        self.assertIn("budget approval", text)


class TestTasks(unittest.TestCase):
    def _store(self, tmpdir):
        return Path(tmpdir) / "tasks.json"

    def test_add_and_list(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            t = add_task(store, "Call Acme", due="2026-11-29", priority="high")
            self.assertEqual(t["id"], 1)
            self.assertEqual(t["status"], "open")
            self.assertEqual(len(list_tasks(store)), 1)

    def test_add_empty_title_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                add_task(self._store(d), "   ")

    def test_add_bad_priority_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                add_task(self._store(d), "X", priority="urgent-now")

    def test_add_bad_due_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                add_task(self._store(d), "X", due="tomorrow")

    def test_ids_increment(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "One")
            self.assertEqual(add_task(store, "Two")["id"], 2)

    def test_complete_task(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "One")
            done = complete_task(store, 1)
            self.assertEqual(done["status"], "done")
            self.assertEqual(list_tasks(store, status="open"), [])

    def test_complete_missing_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(KeyError):
                complete_task(self._store(d), 99)

    def test_remove_task(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "One")
            removed = remove_task(store, 1)
            self.assertEqual(removed["title"], "One")
            self.assertEqual(load_tasks(store), [])

    def test_remove_missing_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(KeyError):
                remove_task(self._store(d), 42)

    def test_sorted_high_priority_first(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "Low one", priority="low", due="2026-11-29")
            add_task(store, "High one", priority="high", due="2026-12-05")
            self.assertEqual(list_tasks(store)[0]["title"], "High one")

    def test_overdue_and_due_soon(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "Late", due="2026-11-20")
            add_task(store, "Soon", due="2026-11-29")
            add_task(store, "Later", due="2026-12-20")
            self.assertEqual([t["title"] for t in overdue_tasks(store, REF)], ["Late"])
            self.assertEqual([t["title"] for t in due_soon_tasks(store, 3, REF)], ["Soon"])

    def test_reminders_text(self):
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "Late", due="2026-11-20", priority="high")
            lines = reminders(store, as_of=REF)
            self.assertEqual(len(lines), 1)
            self.assertIn("OVERDUE", lines[0])
            self.assertIn("Late", lines[0])

    def test_reminders_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(reminders(self._store(d), as_of=REF), [])

    def test_render_empty_and_filled(self):
        self.assertEqual(render_task_list([]), "No tasks.\n")
        with tempfile.TemporaryDirectory() as d:
            store = self._store(d)
            add_task(store, "Buy paper", priority="low")
            out = render_task_list(list_tasks(store))
            self.assertIn("Buy paper", out)
            self.assertIn("#1", out)


if __name__ == "__main__":
    unittest.main()
