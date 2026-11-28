"""Invoice tracking from a local CSV / JSON file.

Overdue chasing list + draft reminder text. Never sends anything.
"""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from .common import is_due_soon, is_overdue, money, parse_date, today


def load_invoices(path: Path) -> list[dict]:
    """Load invoices from CSV or JSON. Normalised to dicts with typed fields."""
    if not path.exists():
        raise FileNotFoundError(f"Invoice file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw if isinstance(raw, list) else raw.get("invoices", [])
    elif suffix == ".csv":
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
    else:
        raise ValueError("Invoice file must be .csv or .json")
    out = []
    for row in rows:
        try:
            amount = money(row.get("amount", 0))
        except (ValueError, TypeError):
            amount = 0.0
        due_raw = str(row.get("due_date", row.get("due", ""))).strip()
        try:
            due = parse_date(due_raw) if due_raw else None
        except ValueError:
            due = None
        out.append({
            "id": str(row.get("id", row.get("invoice_id", row.get("number", "")))).strip(),
            "client": str(row.get("client", row.get("customer", ""))).strip(),
            "email": str(row.get("email", row.get("client_email", ""))).strip(),
            "amount": amount,
            "currency": str(row.get("currency", "USD")).strip() or "USD",
            "due_date": due.isoformat() if due else "",
            "status": str(row.get("status", "unpaid")).strip().lower() or "unpaid",
            "description": str(row.get("description", row.get("notes", ""))).strip(),
        })
    return out


def classify(inv: dict, as_of: date | None = None) -> str:
    """Return 'paid', 'overdue', 'due_soon' or 'unpaid'."""
    ref = as_of or today()
    if inv.get("status") in ("paid", "cancelled"):
        return inv["status"]
    due_raw = inv.get("due_date", "")
    if not due_raw:
        return "unpaid"
    due = parse_date(due_raw)
    if is_overdue(due, ref):
        return "overdue"
    if is_due_soon(due, 3, ref):
        return "due_soon"
    return "unpaid"


def overdue_list(invoices: list[dict], as_of: date | None = None) -> list[dict]:
    ref = as_of or today()
    result = [inv for inv in invoices if classify(inv, ref) == "overdue"]
    result.sort(key=lambda i: i.get("due_date", ""))
    return result


def due_soon_list(invoices: list[dict], days: int = 3, as_of: date | None = None) -> list[dict]:
    ref = as_of or today()
    return [inv for inv in invoices if classify(inv, ref) == "due_soon"]


def totals(invoices: list[dict], as_of: date | None = None) -> dict:
    ref = as_of or today()
    out = {"overdue": 0.0, "due_soon": 0.0, "unpaid": 0.0, "paid": 0.0, "count": len(invoices)}
    for inv in invoices:
        out[classify(inv, ref)] = out.get(classify(inv, ref), 0.0) + inv["amount"]
    return out


def days_overdue(inv: dict, as_of: date | None = None) -> int:
    ref = as_of or today()
    if not inv.get("due_date"):
        return 0
    return max(0, (ref - parse_date(inv["due_date"])).days)


def reminder_text(inv: dict, tone: str = "friendly", as_of: date | None = None) -> str:
    """Draft (never send) a payment-reminder email body for one invoice."""
    ref = as_of or today()
    overdue_days = days_overdue(inv, ref)
    amount = f"{inv['currency']} {inv['amount']:,.2f}"
    if overdue_days > 0:
        subject = f"Reminder: invoice {inv['id']} is {overdue_days} day(s) overdue — {amount}"
        opener = (
            f"I hope you're well. I'm writing about invoice {inv['id']} for {amount}, "
            f"which was due on {inv['due_date']} ({overdue_days} day(s) ago)."
        )
    else:
        subject = f"Friendly reminder: invoice {inv['id']} due {inv.get('due_date', '')} — {amount}"
        opener = (
            f"I hope you're well. This is a friendly reminder that invoice {inv['id']} "
            f"for {amount} is due on {inv.get('due_date', '')}."
        )
    if tone == "firm":
        body = (
            f"{opener} Please arrange payment as soon as possible, or let me know "
            "if there is a problem with the invoice so we can resolve it."
        )
        signoff = "Please confirm when payment has been made."
    elif tone == "formal":
        body = (
            f"{opener} We would be grateful if you could arrange payment at your "
            "earliest convenience, or advise us of any query regarding this invoice."
        )
        signoff = "Thank you for your attention to this matter."
    else:  # friendly
        body = (
            f"{opener} No worries if it slipped your mind — just a gentle nudge. "
            "Let me know if you need the invoice resent or have any questions."
        )
        signoff = "Thanks so much!"
    desc = f" ({inv['description']})" if inv.get("description") else ""
    to = inv.get("email") or inv.get("client") or "(recipient)"
    return (
        f"To: {to}\nSubject: {subject}\n\n"
        f"Hi {inv.get('client') or 'there'},\n\n{body}{desc}\n\n{signoff}\n\n"
        "— DRAFT ONLY. ErrandSeeker does not send email; review and send it yourself.\n"
    )


def chase_list(invoices: list[dict], tone: str = "friendly", as_of: date | None = None) -> str:
    """Render a Markdown chasing list with a draft reminder per overdue invoice."""
    ref = as_of or today()
    overdue = overdue_list(invoices, ref)
    soon = due_soon_list(invoices, ref)
    lines = [f"# Invoice Chase List — {ref.isoformat()}", ""]
    lines.append(f"Overdue: {len(overdue)} | Due soon (3 days): {len(soon)}")
    lines.append("")
    if not overdue and not soon:
        lines.append("Nothing to chase. No invoices are overdue or due soon.")
        return "\n".join(lines) + "\n"
    if overdue:
        lines.append("## Overdue — chase now")
        for inv in overdue:
            lines.append(
                f"- **{inv['id']}** — {inv['client']} — "
                f"{inv['currency']} {inv['amount']:,.2f} — due {inv['due_date']} "
                f"({days_overdue(inv, ref)} day(s) overdue)"
            )
        lines.append("")
        lines.append("## Draft reminders (review before sending — nothing is sent by this tool)")
        for inv in overdue:
            lines.append("")
            lines.append(f"### {inv['id']} — {inv['client']}")
            lines.append("```")
            lines.append(reminder_text(inv, tone, ref).rstrip())
            lines.append("```")
    if soon:
        lines.append("")
        lines.append("## Due soon")
        for inv in soon:
            lines.append(
                f"- **{inv['id']}** — {inv['client']} — "
                f"{inv['currency']} {inv['amount']:,.2f} — due {inv['due_date']}"
            )
    return "\n".join(lines) + "\n"
