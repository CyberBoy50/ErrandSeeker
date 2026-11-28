"""Daily digest: what is due / overdue (tasks + invoices)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .common import today
from .invoices import classify, days_overdue, due_soon_list, overdue_list
from .tasks import due_soon_tasks, list_tasks, overdue_tasks


def build_digest(*, task_store: Path, invoices: list[dict] | None = None,
                 as_of: date | None = None) -> str:
    ref = as_of or today()
    open_tasks = list_tasks(task_store, status="open")
    overdue_t = overdue_tasks(task_store, ref)
    soon_t = due_soon_tasks(task_store, 3, ref)
    invoices = invoices or []
    overdue_i = overdue_list(invoices, ref)
    soon_i = due_soon_list(invoices, ref)

    lines = [f"# Daily Digest — {ref.isoformat()}", ""]
    lines.append("## At a glance")
    lines.append(f"- Open tasks: {len(open_tasks)} ({len(overdue_t)} overdue, {len(soon_t)} due soon)")
    lines.append(f"- Invoices: {len(invoices)} ({len(overdue_i)} overdue, {len(soon_i)} due soon)")
    lines.append("")

    lines.append("## Overdue tasks")
    if overdue_t:
        for t in overdue_t:
            lines.append(f"- [{t['priority']}] {t['title']} — was due {t['due_date']}")
    else:
        lines.append("- None. 🎉")
    lines.append("")

    lines.append("## Due soon (next 3 days)")
    if soon_t:
        for t in soon_t:
            lines.append(f"- [{t['priority']}] {t['title']} — due {t['due_date']}")
    else:
        lines.append("- None.")
    lines.append("")

    lines.append("## Overdue invoices — chase")
    if overdue_i:
        for inv in overdue_i:
            lines.append(
                f"- {inv['id']} — {inv['client']} — {inv['currency']} {inv['amount']:,.2f} "
                f"— due {inv['due_date']} ({days_overdue(inv, ref)}d overdue)"
            )
    else:
        lines.append("- None.")
    lines.append("")

    lines.append("## Invoices due soon")
    if soon_i:
        for inv in soon_i:
            lines.append(f"- {inv['id']} — {inv['client']} — {inv['currency']} {inv['amount']:,.2f} — due {inv['due_date']}")
    else:
        lines.append("- None.")
    lines.append("")
    lines.append("## Top priority today")
    top = open_tasks[0] if open_tasks else None
    if top:
        lines.append(f"- {top['title']} [{top['priority']}]" + (f" — due {top['due_date']}" if top.get("due_date") else ""))
    else:
        lines.append("- Nothing open. Enjoy the day.")
    lines.append("")
    lines.append("> _Drafts and reminders only — ErrandSeeker never sends, posts, cancels or pays anything._")
    return "\n".join(lines) + "\n"
