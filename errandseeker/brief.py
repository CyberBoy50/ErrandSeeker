"""Call / meeting briefs from a local notes or calendar-export file.

Input can be plain text, Markdown, a simple .ics-style export, or JSON.
No live Gmail / Calendar access — everything is read from a local file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .common import find_emails

# Lines like "Attendees: Alice, Bob <bob@example.com>" or "With: ..."
_ATTENDEE_LABELS = ("attendees", "with", "participants", "people")
_AGENDA_LABELS = ("agenda", "topics", "discussion")
_DATE_LABELS = ("date", "when", "time")


def _labelled_lines(text: str) -> dict[str, list[str]]:
    """Group 'Label: value' lines by lower-cased label."""
    out: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = re.match(r"\s*([A-Za-z][A-Za-z ]{1,20})\s*:\s*(.+)", line)
        if m:
            out.setdefault(m.group(1).strip().lower(), []).append(m.group(2).strip())
    return out


def _bullet_items(text: str) -> list[str]:
    items = []
    for line in text.splitlines():
        m = re.match(r"\s*[-*•]\s+(.+)", line)
        if m:
            items.append(m.group(1).strip())
    return items


def parse_notes(text: str) -> dict:
    """Parse free-form notes into structured brief data."""
    labels = _labelled_lines(text)
    bullets = _bullet_items(text)

    title = ""
    for line in text.splitlines():
        s = line.strip().lstrip("#").strip()
        if s and not re.match(r"^[A-Za-z][A-Za-z ]{1,20}\s*:", s):
            title = s
            break

    attendees: list[str] = []
    for lab in _ATTENDEE_LABELS:
        for val in labels.get(lab, []):
            for part in re.split(r"[,;]", val):
                part = part.strip()
                if part and part not in attendees:
                    attendees.append(part)
    # Also pick up bare emails anywhere in the text.
    for email in find_emails(text):
        if email not in attendees and not any(email in a for a in attendees):
            attendees.append(email)

    when = ""
    for lab in _DATE_LABELS:
        if labels.get(lab):
            when = labels[lab][0]
            break

    agenda: list[str] = []
    for lab in _AGENDA_LABELS:
        for val in labels.get(lab, []):
            for part in re.split(r"[,;]", val):
                part = part.strip()
                if part and part not in agenda:
                    agenda.append(part)
    # Bullets under an "Agenda" heading, or all bullets if no agenda label.
    if not agenda:
        agenda = bullets

    # Background: non-label, non-bullet, non-title lines.
    background: list[str] = []
    # "Background:" / "Notes:" labelled lines are content, not metadata.
    for lab in ("background", "notes", "context", "summary"):
        background.extend(labels.get(lab, []))
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "-", "*", "•")):
            continue
        if re.match(r"^[A-Za-z][A-Za-z ]{1,20}\s*:", s):
            continue
        if s == title:
            continue
        background.append(s)

    return {
        "title": title,
        "when": when,
        "attendees": attendees,
        "agenda": agenda,
        "background": background,
        "raw": text,
    }


def parse_ics(text: str) -> dict:
    """Parse a minimal VEVENT block (SUMMARY, DTSTART, ATTENDEE, DESCRIPTION)."""
    fields: dict[str, list[str]] = {}
    for line in text.splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            fields.setdefault(key.strip().upper(), []).append(val.strip())
    summary = fields.get("SUMMARY", ["Untitled meeting"])[0]
    dtstart = fields.get("DTSTART", [""])[0]
    attendees = [a.replace("mailto:", "") for a in fields.get("ATTENDEE", [])]
    desc = fields.get("DESCRIPTION", [""])[0]
    # DESCRIPTION may use \n escapes.
    desc_text = desc.replace("\\n", "\n").replace("\\,", ",")
    parsed = parse_notes(desc_text) if desc_text else {"agenda": [], "background": []}
    return {
        "title": summary,
        "when": dtstart,
        "attendees": attendees,
        "agenda": parsed.get("agenda", []),
        "background": parsed.get("background", []),
        "raw": text,
    }


def load_source(path: Path) -> dict:
    """Load a brief source file (text/markdown/.ics/JSON) into structured data."""
    if not path.exists():
        raise FileNotFoundError(f"Brief source not found: {path}")
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("JSON brief source must be an object")
        return {
            "title": str(data.get("title", data.get("summary", "Untitled meeting"))),
            "when": str(data.get("when", data.get("date", data.get("dtstart", "")))),
            "attendees": [str(a) for a in data.get("attendees", [])],
            "agenda": [str(a) for a in data.get("agenda", data.get("topics", []))],
            "background": [str(b) for b in data.get("background", [])]
            or ([str(data["notes"])] if data.get("notes") else []),
            "raw": text,
        }
    if suffix == ".ics" or "BEGIN:VEVENT" in text:
        return parse_ics(text)
    return parse_notes(text)


def talking_points(data: dict) -> list[str]:
    """Derive talking points: agenda items phrased as questions / actions."""
    points = []
    for item in data.get("agenda", []):
        item = item.strip()
        if not item:
            continue
        if item.endswith("?"):
            points.append(item)
        elif re.match(r"^(decide|agree|confirm|review|discuss|plan|choose)\b", item, re.I):
            points.append(item)
        else:
            points.append(f"Discuss: {item}")
    if not points:
        points.append("Confirm the goal of the call and the next step before ending.")
    return points


def render_brief(data: dict) -> str:
    """Render the structured data as a one-page Markdown brief."""
    lines = [f"# Call Brief: {data.get('title') or 'Untitled meeting'}", ""]
    if data.get("when"):
        lines.append(f"**When:** {data['when']}")
    if data.get("attendees"):
        lines.append(f"**Attendees:** {', '.join(data['attendees'])}")
    lines.append("")
    lines.append("## Agenda")
    for item in data.get("agenda", []) or ["(no agenda in source — ask for one)"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("## Background")
    bg = data.get("background", [])
    lines.extend(f"- {b}" for b in bg) if bg else lines.append("(no background notes in source)")
    lines.append("")
    lines.append("## Talking Points")
    for point in talking_points(data):
        lines.append(f"- {point}")
    lines.append("")
    lines.append("## Next Step")
    lines.append("- Agree the owner and deadline for each action before ending the call.")
    lines.append("")
    lines.append("> _Draft only — ErrandSeeker never sends, posts, cancels or pays anything._")
    return "\n".join(lines) + "\n"


def build_brief(source: Path, output: Path | None = None) -> str:
    """Load a source file, render the brief, optionally save it. Returns text."""
    data = load_source(source)
    text = render_brief(data)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    return text
