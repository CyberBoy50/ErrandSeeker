"""Tests for errandseeker.brief."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from errandseeker.brief import build_brief, load_source, parse_ics, parse_notes, render_brief, talking_points  # noqa: E402

NOTES = """Project kickoff — Q4 website redesign
Date: 2026-12-02
Attendees: Ayesha Khan, Bilal Ahmed <bilal@example.com>
Agenda: budget approval, timeline, homepage design
- Confirm the budget for the redesign
- Agree the launch date

Background line: the client wants a faster homepage.
"""


class TestParseNotes(unittest.TestCase):
    def test_title(self):
        self.assertIn("Project kickoff", parse_notes(NOTES)["title"])

    def test_attendees(self):
        data = parse_notes(NOTES)
        self.assertIn("Ayesha Khan", data["attendees"])
        # Email appears once, inside "Bilal Ahmed <bilal@example.com>" — not duplicated.
        self.assertTrue(any("bilal@example.com" in a for a in data["attendees"]))
        self.assertEqual(len([a for a in data["attendees"] if "bilal@example.com" in a]), 1)

    def test_when(self):
        self.assertEqual(parse_notes(NOTES)["when"], "2026-12-02")

    def test_agenda(self):
        data = parse_notes(NOTES)
        self.assertIn("budget approval", data["agenda"])
        self.assertIn("timeline", data["agenda"])

    def test_bullets_become_agenda_when_no_label(self):
        data = parse_notes("Weekly sync\n- Ship the homepage\n- Fix the form\n")
        self.assertIn("Ship the homepage", data["agenda"])

    def test_empty_notes(self):
        data = parse_notes("")
        self.assertEqual(data["title"], "")
        self.assertEqual(data["attendees"], [])


class TestParseIcs(unittest.TestCase):
    def test_ics_event(self):
        ics = ("BEGIN:VEVENT\nSUMMARY:Kickoff call\nDTSTART:20261202T100000Z\n"
               "ATTENDEE:mailto:bilal@example.com\nDESCRIPTION:Discuss budget\\nAgree date\nEND:VEVENT\n")
        data = parse_ics(ics)
        self.assertEqual(data["title"], "Kickoff call")
        self.assertIn("bilal@example.com", data["attendees"])
        self.assertEqual(data["when"], "20261202T100000Z")


class TestLoadSource(unittest.TestCase):
    def test_text_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.txt"
            p.write_text(NOTES, encoding="utf-8")
            self.assertIn("Ayesha Khan", load_source(p)["attendees"])

    def test_json_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "notes.json"
            p.write_text(json.dumps({"title": "Sync", "when": "2026-12-01",
                                     "attendees": ["Sara"], "agenda": ["budget"],
                                     "background": ["context"]}), encoding="utf-8")
            data = load_source(p)
            self.assertEqual(data["title"], "Sync")
            self.assertEqual(data["agenda"], ["budget"])

    def test_json_must_be_object(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.json"
            p.write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_source(p)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_source(Path("/nope/missing.txt"))


class TestRender(unittest.TestCase):
    def test_render_contains_sections(self):
        text = render_brief(parse_notes(NOTES))
        for section in ("# Call Brief", "## Agenda", "## Background", "## Talking Points", "## Next Step"):
            self.assertIn(section, text)

    def test_render_marks_draft_only(self):
        self.assertIn("never sends", render_brief(parse_notes(NOTES)))

    def test_talking_points_from_agenda(self):
        pts = talking_points({"agenda": ["budget approval", "Decide the launch date"]})
        self.assertTrue(any("budget approval" in p for p in pts))
        self.assertTrue(any("Decide the launch date" in p for p in pts))

    def test_talking_points_fallback_when_empty(self):
        pts = talking_points({"agenda": []})
        self.assertEqual(len(pts), 1)

    def test_build_brief_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "n.txt"
            out = Path(d) / "brief.md"
            src.write_text(NOTES, encoding="utf-8")
            text = build_brief(src, out)
            self.assertTrue(out.exists())
            self.assertIn("Call Brief", out.read_text(encoding="utf-8"))
            self.assertIn("Call Brief", text)


if __name__ == "__main__":
    unittest.main()
