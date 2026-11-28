"""ErrandSeeker CLI entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .brief import build_brief
from .common import APPROVAL_NOTICE, parse_date
from .drafts import draft_email, draft_from_brief, save_draft
from .invoices import chase_list, classify, load_invoices, reminder_text, totals
from .review import build_digest
from .tasks import add_task, complete_task, list_tasks, reminders, remove_task, render_task_list


def default_data_dir() -> Path:
    return Path.home() / ".errandseeker"


def _data_dir(args) -> Path:
    d = Path(args.data_dir).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def _as_of(args):
    return parse_date(args.as_of) if getattr(args, "as_of", None) else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="errandseeker",
        description="ErrandSeeker — local personal task/errand agent. "
                    "Drafts and proposes only; it never sends, posts, cancels or pays anything.",
    )
    parser.add_argument("--version", action="version", version=f"errandseeker {__version__}")
    parser.add_argument("--data-dir", default=str(default_data_dir()),
                        help="Directory for local JSON state (default: ~/.errandseeker)")
    sub = parser.add_subparsers(dest="command", required=True)

    # brief
    p = sub.add_parser("brief", help="Generate a call/meeting brief from a local notes file")
    p.add_argument("--input", required=True, help="Local notes / calendar-export file (.txt/.md/.ics/.json)")
    p.add_argument("--output", help="Save brief as Markdown here")
    p.add_argument("--as-of", help="Reference date YYYY-MM-DD (unused, kept for symmetry)")

    # invoice
    p = sub.add_parser("invoice", help="Track invoices from a local CSV/JSON file")
    p.add_argument("--file", required=True, help="Invoices file (.csv or .json)")
    p.add_argument("--overdue", action="store_true", help="Show only overdue invoices")
    p.add_argument("--chase", action="store_true", help="Print chasing list with draft reminders")
    p.add_argument("--tone", default="friendly", choices=["friendly", "firm", "formal"])
    p.add_argument("--output", help="Save the chase list here")
    p.add_argument("--as-of", help="Reference date YYYY-MM-DD")

    # draft
    p = sub.add_parser("draft", help="Draft a reply email and save it as a file (never sends)")
    p.add_argument("--to", required=True, help="Recipient email or name")
    p.add_argument("--subject", required=True)
    p.add_argument("--context", default="", help="What the reply should say")
    p.add_argument("--brief", help="Brief Markdown file to base the reply on")
    p.add_argument("--tone", default="friendly", choices=["friendly", "firm", "formal", "concise"])
    p.add_argument("--sender", default="")
    p.add_argument("--point", action="append", default=[], help="Key point to include (repeatable)")
    p.add_argument("--output", required=True, help="Save the draft email here")

    # tasks
    p = sub.add_parser("tasks", help="Errand/task list")
    tp = p.add_subparsers(dest="task_cmd", required=True)
    pa = tp.add_parser("add", help="Add a task")
    pa.add_argument("title")
    pa.add_argument("--due", help="Due date YYYY-MM-DD")
    pa.add_argument("--priority", default="medium", choices=["low", "medium", "high"])
    pa.add_argument("--notes", default="")
    pa.add_argument("--category", default="")
    pl = tp.add_parser("list", help="List tasks")
    pl.add_argument("--status", choices=["open", "done", "cancelled"])
    pl.add_argument("--priority", choices=["low", "medium", "high"])
    pd = tp.add_parser("done", help="Mark a task done")
    pd.add_argument("id", type=int)
    pr = tp.add_parser("remove", help="Remove a task")
    pr.add_argument("id", type=int)
    pm = tp.add_parser("remind", help="Show reminders for overdue / due-soon tasks")
    pm.add_argument("--days", type=int, default=3)
    pm.add_argument("--as-of", help="Reference date YYYY-MM-DD")

    # review
    p = sub.add_parser("review", help="Daily digest of what is due / overdue")
    p.add_argument("--invoices", help="Optional invoices file (.csv/.json) to include")
    p.add_argument("--output", help="Save the digest as Markdown here")
    p.add_argument("--as-of", help="Reference date YYYY-MM-DD")

    args = parser.parse_args(argv)
    data_dir = _data_dir(args)
    task_store = data_dir / "tasks.json"

    try:
        if args.command == "brief":
            text = build_brief(Path(args.input),
                               Path(args.output) if args.output else None)
            print(text, end="")
            if args.output:
                print(f"[saved to {args.output}]")
            return 0

        if args.command == "invoice":
            invoices = load_invoices(Path(args.file))
            ref = _as_of(args)
            if args.chase:
                text = chase_list(invoices, tone=args.tone, as_of=ref)
                if args.output:
                    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
                    Path(args.output).write_text(text, encoding="utf-8")
                    print(f"[chase list saved to {args.output}]")
                print(text, end="")
                return 0
            rows = [inv for inv in invoices
                    if not args.overdue or classify(inv, ref) == "overdue"]
            t = totals(invoices, ref)
            print(f"Invoices: {len(invoices)} | overdue {t['overdue']:.2f} | "
                  f"due soon {t['due_soon']:.2f} | unpaid {t['unpaid']:.2f} | paid {t['paid']:.2f}")
            for inv in rows:
                print(f"- {inv['id']} | {inv['client']} | {inv['currency']} {inv['amount']:,.2f} "
                      f"| due {inv['due_date'] or '—'} | {classify(inv, ref)}")
            return 0

        if args.command == "draft":
            if args.brief:
                brief_text = Path(args.brief).read_text(encoding="utf-8")
                text = draft_from_brief(brief_text, to=args.to, subject=args.subject,
                                        tone=args.tone, sender=args.sender)
            else:
                text = draft_email(to=args.to, subject=args.subject, context=args.context,
                                   tone=args.tone, sender=args.sender, points=args.point)
            save_draft(text, Path(args.output))
            print(text, end="")
            print(f"[draft saved to {args.output} — NOT sent. {APPROVAL_NOTICE}]")
            return 0

        if args.command == "tasks":
            if args.task_cmd == "add":
                task = add_task(task_store, args.title, due=args.due,
                                priority=args.priority, notes=args.notes, category=args.category)
                print(f"Added #{task['id']}: {task['title']} [{task['priority']}]"
                      + (f" due {task['due_date']}" if task["due_date"] else ""))
                return 0
            if args.task_cmd == "list":
                print(render_task_list(list_tasks(task_store, status=args.status, priority=args.priority)), end="")
                return 0
            if args.task_cmd == "done":
                task = complete_task(task_store, args.id)
                print(f"Done #{task['id']}: {task['title']}")
                return 0
            if args.task_cmd == "remove":
                task = remove_task(task_store, args.id)
                print(f"Removed #{task['id']}: {task['title']}")
                return 0
            if args.task_cmd == "remind":
                ref = parse_date(args.as_of) if args.as_of else None
                lines = reminders(task_store, days=args.days, as_of=ref)
                print("\n".join(lines) if lines else "Nothing overdue or due soon.")
                return 0

        if args.command == "review":
            invoices = load_invoices(Path(args.invoices)) if args.invoices else []
            text = build_digest(task_store=task_store, invoices=invoices, as_of=_as_of(args))
            if args.output:
                Path(args.output).parent.mkdir(parents=True, exist_ok=True)
                Path(args.output).write_text(text, encoding="utf-8")
                print(f"[digest saved to {args.output}]")
            print(text, end="")
            return 0
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
