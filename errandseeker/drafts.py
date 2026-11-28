"""Draft reply emails from a brief + tone. Saved as files. Never sends."""

from __future__ import annotations

from pathlib import Path

from .common import normalise_tone

_GREETINGS = {
    "formal": "Dear {name},",
    "friendly": "Hi {name},",
    "firm": "Hello {name},",
    "concise": "Hi {name},",
}

_CLOSINGS = {
    "formal": "Kind regards,",
    "friendly": "Best wishes,",
    "firm": "Regards,",
    "concise": "Thanks,",
}


def draft_email(*, to: str, subject: str, context: str, tone: str = "friendly",
                sender: str = "", points: list[str] | None = None) -> str:
    """Build a draft email body. Returns the full draft text (headers + body)."""
    tone = normalise_tone(tone)
    name = (to.split("@")[0].replace(".", " ").replace("_", " ").title()
            if "@" in to else to) or "there"
    greeting = _GREETINGS[tone].format(name=name)
    closing = _CLOSINGS[tone]
    lines = [
        f"To: {to}",
        f"Subject: {subject}",
        "",
        greeting,
        "",
    ]
    ctx = (context or "").strip()
    if ctx:
        lines.append(ctx)
        lines.append("")
    pts = [p for p in (points or []) if p.strip()]
    if pts:
        if tone == "concise":
            lines.append("Key points:")
            lines.extend(f"- {p}" for p in pts)
        else:
            lines.append("To summarise:")
            lines.extend(f"- {p}" for p in pts)
        lines.append("")
    if tone == "firm":
        lines.append("Please let me know your decision by reply, so we can move forward.")
    elif tone == "formal":
        lines.append("Please do not hesitate to let me know if you need anything further.")
    elif tone == "concise":
        lines.append("Let me know if that works.")
    else:
        lines.append("Happy to discuss further — just let me know what works for you.")
    lines.append("")
    lines.append(closing)
    if sender:
        lines.append(sender)
    lines.append("")
    lines.append("— DRAFT ONLY. ErrandSeeker does not send email; review and send it yourself.")
    return "\n".join(lines) + "\n"


def save_draft(text: str, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return output


def draft_from_brief(brief_text: str, *, to: str, subject: str, tone: str = "friendly",
                     sender: str = "") -> str:
    """Draft a reply using a rendered brief as context (talking points reused)."""
    points = []
    in_points = False
    for line in brief_text.splitlines():
        if line.strip().lower().startswith("## talking points"):
            in_points = True
            continue
        if in_points:
            if line.startswith("##"):
                break
            if line.strip().startswith("- "):
                points.append(line.strip()[2:])
    # First paragraph of background as context.
    context = ""
    for line in brief_text.splitlines():
        if line.strip().startswith("- ") and "Background" not in line:
            continue
    return draft_email(to=to, subject=subject, context=(
        "Following up on our call — here is a short summary of what we discussed "
        "and the next steps."
    ), tone=tone, sender=sender, points=points)
