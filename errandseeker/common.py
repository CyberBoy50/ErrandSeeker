"""Shared helpers: dates, JSON store, validation, approval-gate banner."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

APPROVAL_NOTICE = (
    "ErrandSeeker never sends, posts, cancels or pays anything. "
    "It only drafts and proposes — you decide and you send."
)

VALID_PRIORITIES = ("low", "medium", "high")
VALID_STATUSES = ("open", "done", "cancelled")
VALID_TONES = ("formal", "friendly", "firm", "concise")
VALID_INVOICE_STATUSES = ("unpaid", "paid", "overdue", "cancelled")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def parse_date(value: str) -> date:
    """Parse YYYY-MM-DD (also accepts YYYY/MM/DD). Raises ValueError."""
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date {value!r}: expected YYYY-MM-DD")


def today() -> date:
    return date.today()


def days_between(d1: date, d2: date) -> int:
    """Signed days from d1 to d2 (d2 - d1)."""
    return (d2 - d1).days


def is_overdue(due: date, as_of: date | None = None) -> bool:
    return due < (as_of or today())


def is_due_soon(due: date, days: int = 3, as_of: date | None = None) -> bool:
    ref = as_of or today()
    delta = (due - ref).days
    return 0 <= delta <= days


def normalise_priority(value: str) -> str:
    v = value.strip().lower()
    if v in ("urgent", "critical"):
        return "high"
    if v not in VALID_PRIORITIES:
        raise ValueError(f"Invalid priority {value!r}: choose low, medium or high")
    return v


def normalise_tone(value: str) -> str:
    v = value.strip().lower()
    if v not in VALID_TONES:
        raise ValueError(f"Invalid tone {value!r}: choose {', '.join(VALID_TONES)}")
    return v


def find_emails(text: str) -> list[str]:
    seen: list[str] = []
    for m in EMAIL_RE.findall(text or ""):
        if m not in seen:
            seen.append(m)
    return seen


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def next_id(items: list[dict]) -> int:
    return max((int(i.get("id", 0)) for i in items), default=0) + 1


def money(value) -> float:
    """Parse an amount like '1,250.00', '$120', '120 PKR' -> float."""
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("$", "").replace("PKR", "").strip()
    return float(s)
