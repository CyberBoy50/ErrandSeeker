"""Errand / task list with due dates, priorities and reminders (local JSON)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .common import is_due_soon, is_overdue, load_json, next_id, normalise_priority, parse_date, save_json, today

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def load_tasks(store: Path) -> list[dict]:
    return load_json(store, [])


def save_tasks(store: Path, tasks: list[dict]) -> None:
    save_json(store, tasks)


def add_task(store: Path, title: str, *, due: str | None = None,
             priority: str = "medium", notes: str = "", category: str = "") -> dict:
    if not title.strip():
        raise ValueError("Task title cannot be empty")
    priority = normalise_priority(priority)
    due_date = parse_date(due).isoformat() if due else ""
    tasks = load_tasks(store)
    task = {
        "id": next_id(tasks),
        "title": title.strip(),
        "due_date": due_date,
        "priority": priority,
        "status": "open",
        "notes": notes.strip(),
        "category": category.strip(),
        "created": today().isoformat(),
    }
    tasks.append(task)
    save_tasks(store, tasks)
    return task


def complete_task(store: Path, task_id: int) -> dict:
    tasks = load_tasks(store)
    for t in tasks:
        if int(t["id"]) == task_id:
            t["status"] = "done"
            save_tasks(store, tasks)
            return t
    raise KeyError(f"No task with id {task_id}")


def remove_task(store: Path, task_id: int) -> dict:
    tasks = load_tasks(store)
    for i, t in enumerate(tasks):
        if int(t["id"]) == task_id:
            removed = tasks.pop(i)
            save_tasks(store, tasks)
            return removed
    raise KeyError(f"No task with id {task_id}")


def list_tasks(store: Path, *, status: str | None = None,
               priority: str | None = None, as_of: date | None = None) -> list[dict]:
    tasks = load_tasks(store)
    if status:
        tasks = [t for t in tasks if t.get("status") == status]
    if priority:
        tasks = [t for t in tasks if t.get("priority") == normalise_priority(priority)]
    def sort_key(t):
        due = t.get("due_date") or "9999-12-31"
        return (PRIORITY_ORDER.get(t.get("priority", "medium"), 1), due)
    return sorted(tasks, key=sort_key)


def overdue_tasks(store: Path, as_of: date | None = None) -> list[dict]:
    ref = as_of or today()
    return [t for t in list_tasks(store, status="open")
            if t.get("due_date") and is_overdue(parse_date(t["due_date"]), ref)]


def due_soon_tasks(store: Path, days: int = 3, as_of: date | None = None) -> list[dict]:
    ref = as_of or today()
    return [t for t in list_tasks(store, status="open")
            if t.get("due_date") and is_due_soon(parse_date(t["due_date"]), days, ref)]


def reminders(store: Path, days: int = 3, as_of: date | None = None) -> list[str]:
    """Human-readable reminder lines for overdue + due-soon open tasks."""
    ref = as_of or today()
    lines = []
    for t in overdue_tasks(store, ref):
        overdue_days = (ref - parse_date(t["due_date"])).days
        lines.append(f"OVERDUE: [{t['priority']}] {t['title']} — was due {t['due_date']} ({overdue_days}d ago)")
    for t in due_soon_tasks(store, days, ref):
        lines.append(f"DUE SOON: [{t['priority']}] {t['title']} — due {t['due_date']}")
    return lines


def render_task_list(tasks: list[dict]) -> str:
    if not tasks:
        return "No tasks.\n"
    lines = []
    for t in tasks:
        mark = "✓" if t.get("status") == "done" else "☐"
        due = f" due {t['due_date']}" if t.get("due_date") else " (no due date)"
        cat = f" [{t['category']}]" if t.get("category") else ""
        lines.append(f"{mark} #{t['id']} [{t['priority']}] {t['title']}{due}{cat}")
        if t.get("notes"):
            lines.append(f"    {t['notes']}")
    return "\n".join(lines) + "\n"
